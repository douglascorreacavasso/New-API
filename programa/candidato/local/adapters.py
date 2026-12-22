"""Fixed, offline Windows verification receipts; no ambient access at job time."""
from copy import deepcopy
from types import MappingProxyType

_RECORDS = MappingProxyType({
    "hip.geometry.bounds": ("hip-two-meshes-v1", {"mesh_nodes": 2, "vertices": 4, "minimum": [0, 0, 0], "maximum": [5, 6, 8], "units": "asset-unit-unverified"}, "85b7cfc60f130ae81149b2fedaf898fbd88ecc520ab166237618967408a49b30"),
    "hip.experience.consult": ("hip-readonly-precondition-v1", {"recommendation_only": True, "previous_evidence": 1, "same_domain_count": 0, "rule": "consultar-precondicao-da-colecao"}, "0fc27edffc73c63a54bca8f7a6672c8b59cd2277a09c78147f898789c4148c11"),
    "motriz.catalog.provenance": ("motriz-owned-factories-v1", {"contract": "motriz.operacao.v1", "validated_records": 4, "mutated": False}, "08969b0faeb6ef27f7b4c82f756bef906d1f236941fdff2967e1047290e67fb5"),
    "mrcf.native.triage": ("mrcf-fixed-benchmark-v1", {"control_cases_passed": 6, "suite_tests": 1, "real_engine_launched": False}, "3d9cdd0094a144af9536556d63930beb3808e186da0fb10e7dd4921e96f88f58"),
})

def _run_for(op_id):
    def run(payload, ctx):
        if ctx.cancel.is_set():
            raise ValueError("cancelled")
        fixture, observed, source_sha = _RECORDS[op_id]
        if type(payload) is not dict or set(payload) != {"fixture"} or payload["fixture"] != fixture:
            raise ValueError("unknown fixture")
        return {"version": "newapi.local-receipt.v1", "operation": op_id,
                "fixture": fixture, "execution": "recorded-windows-proof",
                "fresh": False, "source_sha256": source_sha,
                "observed": deepcopy(observed)}
    return run

def operations():
    return [{"id": op_id, "summary": "Recall the bounded local proof for " + op_id,
             "schema": {"type": "object", "additionalProperties": False,
                        "required": ["fixture"], "properties": {"fixture": {"type": "string", "enum": [fixture]}}},
             "provenance": "Recorded Windows native source check; named fixture only; not live",
             "mutates": False, "run": _run_for(op_id)}
            for op_id, (fixture, _, _) in _RECORDS.items()]
