"""Fixed wrapper around pinned authored ECO source; no dynamic input paths or code."""
import hashlib,importlib.util,json,math,sys
from pathlib import Path
ECO_SHA="1e6472f392426431f388c0f0b1fdb1ce8bbfdbe93d09870c5796054801f13281"
def main():
 p=Path(sys.argv[1]);raw=p.read_bytes()
 if hashlib.sha256(raw).hexdigest()!=ECO_SHA:raise ValueError("eco source pin")
 req=json.loads(sys.stdin.read(8193))
 v=req.get("values")
 if set(req)!={"schema","version","unit","values"} or req["schema"]!="newapi.eco.input/1" or req["version"]!="1.0.0" or req["unit"]!="mm" or not isinstance(v,list) or not 1<=len(v)<=64 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>1e6 for x in v):raise ValueError("request contract")
 spec=importlib.util.spec_from_file_location("eco_pinned",p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 result=m.executar({"valores":v},{"permutacoes":50,"desvios_corte":6.0,"janela":1})
 r=result.get("resultado")
 if not isinstance(r,dict) or not math.isfinite(r.get("media",float("nan"))) or type(r.get("n")) is not int or not 1<=r["n"]<=64:raise ValueError("ECO result invalid")
 print(json.dumps({"schema":"eco.summary.mm/1","version":"1.0.0","unit":"mm","mean":r["media"],"n":r["n"]},allow_nan=False))
if __name__=="__main__":
 try:main()
 except (ValueError,TypeError,KeyError,OSError):print(json.dumps({"error":"eco_contract_or_source"}));sys.exit(2)
