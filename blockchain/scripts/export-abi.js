// Copies the compiled ABI + bytecode into the Flask backend (backend/contract/).
const fs = require("fs");
const path = require("path");
const art = require("../artifacts/contracts/MediTraceRegistry.sol/MediTraceRegistry.json");
const out = path.join(__dirname, "..", "..", "backend", "contract", "MediTraceRegistry.json");
fs.writeFileSync(out, JSON.stringify({ contractName: art.contractName, abi: art.abi, bytecode: art.bytecode }, null, 1));
console.log("ABI exported to", out);
