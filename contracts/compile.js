// Compiles AuditLog.sol and writes AuditLog.json (abi + bytecode) next to it.
const fs = require("fs");
const path = require("path");
const solc = require("solc");

const source = fs.readFileSync(path.join(__dirname, "AuditLog.sol"), "utf8");
const input = {
  language: "Solidity",
  sources: { "AuditLog.sol": { content: source } },
  settings: {
    evmVersion: "paris", // runs on every local chain, including eth-tester
    outputSelection: { "*": { "*": ["abi", "evm.bytecode.object"] } },
  },
};

const output = JSON.parse(solc.compile(JSON.stringify(input)));
const errors = (output.errors || []).filter((e) => e.severity === "error");
if (errors.length) {
  errors.forEach((e) => console.error(e.formattedMessage));
  process.exit(1);
}

const c = output.contracts["AuditLog.sol"].AuditLog;
fs.writeFileSync(
  path.join(__dirname, "AuditLog.json"),
  JSON.stringify({ abi: c.abi, bytecode: "0x" + c.evm.bytecode.object }, null, 2)
);
console.log("Wrote contracts/AuditLog.json");