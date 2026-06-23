import os
import re
import fitz
import torch
import numpy as np
from itertools import combinations
from torch_geometric.data import Data
from torch_geometric.nn import SAGEConv
import torch.nn.functional as F


# ─── GraphSAGE Model ──────────────────────────────────────────────────────

class GraphSAGE(torch.nn.Module):
    def __init__(self, in_channels, hidden_channels, out_channels):
        super().__init__()
        self.conv1 = SAGEConv(in_channels, hidden_channels)
        self.conv2 = SAGEConv(hidden_channels, out_channels)

    def forward(self, x, edge_index):
        x = self.conv1(x, edge_index)
        x = F.relu(x)
        x = F.dropout(x, p=0.3, training=self.training)
        x = self.conv2(x, edge_index)
        return x


# ─── Entity extraction ────────────────────────────────────────────────────

def extract_text(path: str) -> str:
    if not path.endswith(".pdf"):
        return ""
    doc  = fitz.open(path)
    text = "".join(p.get_text() for p in doc)
    doc.close()
    return text


def extract_entities(text: str) -> dict:
    return {
        "pan":      list(set(re.findall(r'\b[A-Z]{5}[0-9]{4}[A-Z]\b', text))),
        "aadhaar":  list(set(re.findall(r'\b\d{4}\s\d{4}\s\d{4}\b', text))),
        "amounts":  list(set(re.findall(
                        r'(?:₹|Rs\.?)\s?[\d,]+(?:\.\d{1,2})?', text)))[:10],
        "employers": list(set(re.findall(
                        r'([A-Z][A-Za-z\s]+(?:Pvt\.?\s*Ltd\.?|Ltd\.?|Inc\.?))',
                        text)))[:5],
    }


def build_node_features(entities: dict, text: str) -> torch.Tensor:
    """Convert entity profile to a fixed-size feature vector."""
    return torch.tensor([[
        float(len(entities.get("pan",      []))),
        float(len(entities.get("aadhaar",  []))),
        float(len(entities.get("amounts",  []))),
        float(len(entities.get("employers",[]))),
        float(len(text.split())),                    # word count
        1.0 if any("will" in t.lower() or
                   "shall" in t.lower()
                   for t in text.split("."))
            else 0.0,                                # future tense
        float(min(len(text), 5000)) / 5000.0,        # text length normalised
        1.0 if re.search(r'\b\d{4}\s\d{4}\s\d{4}\b', text) else 0.0,
    ]], dtype=torch.float)


# ─── Graph builder ────────────────────────────────────────────────────────

def build_pyg_graph(file_paths: list) -> tuple:
    """
    Build a PyTorch Geometric graph from multiple documents.
    Returns (Data, profiles) tuple.
    """
    profiles = []
    for path in file_paths:
        text     = extract_text(path)
        entities = extract_entities(text)
        features = build_node_features(entities, text)
        profiles.append({
            "path":     path,
            "text":     text,
            "entities": entities,
            "features": features
        })

    # Node features: stack all document feature vectors
    x = torch.cat([p["features"] for p in profiles], dim=0)

    # Build edges based on shared entities
    edge_src, edge_dst = [], []
    for i, j in combinations(range(len(profiles)), 2):
        e1 = profiles[i]["entities"]
        e2 = profiles[j]["entities"]
        shared = (
            set(e1["pan"])      & set(e2["pan"])      or
            set(e1["aadhaar"])  & set(e2["aadhaar"])  or
            set(e1["employers"])& set(e2["employers"])
        )
        if shared:
            edge_src.extend([i, j])
            edge_dst.extend([j, i])

    if edge_src:
        edge_index = torch.tensor(
            [edge_src, edge_dst], dtype=torch.long
        )
    else:
        # No edges — create self-loops
        n = len(profiles)
        edge_index = torch.tensor(
            [list(range(n)), list(range(n))],
            dtype=torch.long
        )

    return Data(x=x, edge_index=edge_index), profiles


# ─── Contradiction detection ──────────────────────────────────────────────

def detect_contradictions_pyg(profiles: list) -> list:
    """Detect entity contradictions across document profiles."""
    flags = []
    for p1, p2 in combinations(profiles, 2):
        n1 = os.path.basename(p1["path"])
        n2 = os.path.basename(p2["path"])
        e1 = p1["entities"]
        e2 = p2["entities"]

        # PAN mismatch
        if e1["pan"] and e2["pan"] and not (
            set(e1["pan"]) & set(e2["pan"])
        ):
            flags.append(
                f"⚠ PAN mismatch between '{n1}' and '{n2}': "
                f"{e1['pan']} vs {e2['pan']}"
            )

        # Aadhaar mismatch
        if e1["aadhaar"] and e2["aadhaar"] and not (
            set(e1["aadhaar"]) & set(e2["aadhaar"])
        ):
            flags.append(
                f"⚠ Aadhaar mismatch between '{n1}' and '{n2}'"
            )

        # Employer mismatch
        emp1 = {e.lower().strip() for e in e1["employers"]}
        emp2 = {e.lower().strip() for e in e2["employers"]}
        if emp1 and emp2 and not (emp1 & emp2):
            flags.append(
                f"⚠ Employer mismatch between '{n1}' and '{n2}'"
            )

    return flags


# ─── Main entry point ─────────────────────────────────────────────────────

def analyze_documents_pyg(file_paths: list) -> dict:
    """
    Main entry point for PyG-based GNN analysis.
    Accepts list of file paths, returns analysis results.
    """
    if len(file_paths) < 2:
        return {
            "layer":     "GraphSAGE Cross-Document Analysis",
            "gnn_score": 0,
            "findings":  [
                "Only one document — GNN requires at least 2 to compare"
            ],
            "risk_flag": False,
            "skipped":   True
        }

    # Build graph
    graph, profiles = build_pyg_graph(file_paths)

    # Run GraphSAGE (inference mode)
    model = GraphSAGE(
        in_channels     = 8,
        hidden_channels = 16,
        out_channels    = 8
    )
    model.eval()
    with torch.no_grad():
        embeddings = model(graph.x, graph.edge_index)

    # Compute pairwise embedding distances
    # High distance = documents are semantically dissimilar
    # (suspicious for docs from same applicant)
    anomaly_scores = []
    for i, j in combinations(range(len(profiles)), 2):
        dist = float(torch.dist(
            embeddings[i], embeddings[j]
        ).item())
        anomaly_scores.append(dist)

    max_dist = max(anomaly_scores) if anomaly_scores else 0
    avg_dist = sum(anomaly_scores) / len(anomaly_scores) \
               if anomaly_scores else 0

    # Detect contradictions
    contradiction_flags = detect_contradictions_pyg(profiles)
    warning_count       = len(contradiction_flags)

    # Score based on contradictions + embedding distance
    base_score = warning_count * 35
    dist_score = min(20, int(avg_dist * 10))
    gnn_score  = min(100, base_score + dist_score)

    findings = []
    if not contradiction_flags:
        findings.append(
            "✓ No cross-document contradictions detected "
            "— entities consistent across all documents"
        )
    else:
        findings = contradiction_flags

    # Build document summaries
    doc_summaries = []
    for p in profiles:
        e = p["entities"]
        doc_summaries.append({
            "document":  os.path.basename(p["path"]),
            "pan":       e["pan"][:3],
            "aadhaar":   e["aadhaar"][:2],
            "employers": e["employers"][:3],
            "amounts":   e["amounts"][:5],
        })

    return {
        "layer":              "GraphSAGE Cross-Document Analysis",
        "gnn_score":          gnn_score,
        "model":              "GraphSAGE (PyTorch Geometric)",
        "documents_analyzed": len(file_paths),
        "graph_stats": {
            "nodes":      graph.num_nodes,
            "edges":      graph.num_edges,
            "avg_distance": round(avg_dist, 4),
            "max_distance": round(max_dist, 4),
        },
        "document_profiles": doc_summaries,
        "warnings_found":    warning_count,
        "findings":          findings,
        "risk_flag":         gnn_score > 30
    }