// Deploys MediTraceRegistry and writes address + ABI for the Flask backend.
const fs = require("fs");
const path = require("path");
const hre = require("hardhat");

async function main() {
  const Registry = await hre.ethers.getContractFactory("MediTraceRegistry");
  const registry = await Registry.deploy();
  await registry.waitForDeployment();
  const address = await registry.getAddress();
  const artifact = await hre.artifacts.readArtifact("MediTraceRegistry");
  const out = path.join(__dirname, "..", "deployment.json");
  fs.writeFileSync(out, JSON.stringify({ address, abi: artifact.abi, network: hre.network.name }, null, 2));
  console.log(`MediTraceRegistry deployed to ${address} (saved to deployment.json)`);
}

main().catch((e) => { console.error(e); process.exit(1); });
