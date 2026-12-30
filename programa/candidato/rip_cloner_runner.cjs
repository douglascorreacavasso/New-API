"use strict";
// Fixed native module, verified before require; no file access from DTO.
const fs=require("fs"),crypto=require("crypto");
const args=process.argv.slice(2);
if(args.length!==2||!/^[a-f0-9]{64}$/.test(args[1]))throw Error("invalid binding");
const source=fs.readFileSync(args[0]);
if(crypto.createHash("sha256").update(source).digest("hex")!==args[1])throw Error("source mismatch");
const raw=fs.readFileSync(0,"utf8");
if(raw.length>16384)throw Error("input bound");
const p=JSON.parse(raw);
if(!Array.isArray(p.files)||p.files.length<1||p.files.length>64||Object.keys(p).length!==1)throw Error("invalid dto");
for(const f of p.files){
 if(!f||Object.keys(f).length!==2||typeof f.path!=="string"||f.path.length>160||!Number.isSafeInteger(f.size)||f.size<0||f.size>1e12)throw Error("invalid metadata");
 if(f.path.startsWith("/")||f.path.includes("\\")||f.path.includes(":")||f.path.split("/").some(p=>p==="."||p===".."||!p))throw Error("invalid path");
}
const create=require(args[0]), native=create();
if(typeof native.report!=="function")throw Error("missing native capability");
const n=native.report(p.files);
const projection={schema:n.schema,platform:n.platform,confidence:n.confidence,totalFiles:n.totalFiles,totalBytes:n.totalBytes,dataFiles:n.dataFiles};
process.stdout.write(JSON.stringify(projection));
