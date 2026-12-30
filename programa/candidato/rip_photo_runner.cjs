"use strict";
// Calls only source() from the exact RIP Photo module; never build().
const fs=require("fs"),crypto=require("crypto");
const args=process.argv.slice(2);
if(args.length!==2||!/^[a-f0-9]{64}$/.test(args[1]))throw Error("invalid binding");
const content=fs.readFileSync(args[0]);
if(crypto.createHash("sha256").update(content).digest("hex")!==args[1])throw Error("source mismatch");
const raw=fs.readFileSync(0,"utf8");if(raw.length>16384)throw Error("DTO exceeds bound");
const data=JSON.parse(raw);
if(Object.keys(data).length!==2||data.lang!=="CS"||!Array.isArray(data.boxes)||data.boxes.length<1||data.boxes.length>12)throw Error("invalid fixed template");
for(const b of data.boxes){
 if(!b||Object.keys(b).length!==3||!Array.isArray(b.rect)||b.rect.length!==4||!b.rect.every(n=>Number.isInteger(n)&&n>=0&&n<=4096)||typeof b.text!=="string"||typeof b.action!=="string"||b.text.length>160||b.action.length>160)throw Error("invalid box");
}
const source=require(args[0]).source(data);
if(typeof source!=="string"||source.length>16000)throw Error("invalid source");
process.stdout.write(JSON.stringify({source,lang:"CS",visual_only:true}));
