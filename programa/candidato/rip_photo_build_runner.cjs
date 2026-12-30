"use strict";
const fs=require("fs"),crypto=require("crypto"),path=require("path");
const args=process.argv.slice(2);
if(args.length!==4||!/^[a-f0-9]{64}$/.test(args[1])||path.basename(args[2])!=="visual-rip-build"||fs.existsSync(args[2]))throw Error("invalid build binding");
const moduleBytes=fs.readFileSync(args[0]);
if(crypto.createHash("sha256").update(moduleBytes).digest("hex")!==args[1])throw Error("source pin mismatch");
if(path.resolve(process.env.SystemRoot)!==path.resolve(args[3]))throw Error("compiler root mismatch");
const raw=fs.readFileSync(0,"utf8");if(raw.length>400000)throw Error("input bound");
const d=JSON.parse(raw);
if(Object.keys(d).sort().join(",")!=="boxes,img,lang,logo"||d.lang!=="CS"||!Array.isArray(d.boxes)||d.boxes.length<1||d.boxes.length>12)throw Error("invalid build dto"); 
for(const b of d.boxes)if(!b||Object.keys(b).sort().join(",")!=="action,rect,text")throw Error("invalid box");
const foto=require(args[0]),source=foto.source({lang:"CS",boxes:d.boxes});
// The only compiler path and arguments are in the exact pinned native RIP module.
foto.build(args[2],d);
process.stdout.write(JSON.stringify({source_sha256:crypto.createHash("sha256").update(source,"utf8").digest("hex"),visual_only:true,compiled:true}));
