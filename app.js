// Verdict frontend — talks directly to the deployed Intelligent Contract
// on GenLayer Studio via genlayer-js. No backend, no build step.
import { createClient } from "https://esm.sh/genlayer-js@1.1.8";
import { studionet } from "https://esm.sh/genlayer-js@1.1.8/chains";

const CONTRACT = "0x62e7d5CAc5600818811fd9378484428939FD9602";
const REPO = "https://github.com/islmrafi16-create/verdict-ai-argument-judge";
const EXPLORER = "https://explorer-studio.genlayer.com";

const $ = (id) => document.getElementById(id);
$("contract-address").textContent = CONTRACT;
$("contract-link").href = `${EXPLORER}/address/${CONTRACT}`;
$("repo-link").href = REPO;

const readClient = createClient({ chain: studionet });
let account = null;

function esc(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function verdictHtml(v) {
  const winnerLabel = v.winner === "draw" ? "Draw" : `Argument ${v.winner} wins`;
  const row = (label, a, b) =>
    `<tr><td>${label}</td><td>${a}</td><td>${b}</td></tr>`;
  return `<article class="verdict">
    <h3>#${v.id} — ${esc(v.topic)}</h3>
    <p class="winner ${esc(v.winner)}">${winnerLabel}
      (${v.scores.a.total} – ${v.scores.b.total})</p>
    <table>
      <tr><th></th><th>A</th><th>B</th></tr>
      ${row("Clarity", v.scores.a.clarity, v.scores.b.clarity)}
      ${row("Evidence", v.scores.a.evidence, v.scores.b.evidence)}
      ${row("Rebuttal", v.scores.a.rebuttal, v.scores.b.rebuttal)}
      ${row("<strong>Total</strong>", `<strong>${v.scores.a.total}</strong>`,
            `<strong>${v.scores.b.total}</strong>`)}
    </table>
    <p>${esc(v.reasoning)}</p>
    <div class="args">
      <p><strong>A:</strong> ${esc(v.argument_a)}</p>
      <p><strong>B:</strong> ${esc(v.argument_b)}</p>
    </div>
  </article>`;
}

async function loadVerdicts() {
  const box = $("verdicts");
  try {
    const raw = await readClient.readContract({
      address: CONTRACT,
      functionName: "get_recent",
      args: [5],
    });
    const verdicts = JSON.parse(raw);
    box.innerHTML = verdicts.length
      ? verdicts.map(verdictHtml).join("")
      : "<p>No verdicts yet — submit the first debate above.</p>";
  } catch (error) {
    box.innerHTML = `<p>Could not read the contract right now (${esc(error.message)}).
      The contract is at <code>${CONTRACT}</code> on GenLayer Studio.</p>`;
  }
}

async function connectWallet() {
  if (!window.ethereum) {
    throw new Error("No browser wallet found. Install MetaMask (or similar) to judge a debate; verdicts below are readable without one.");
  }
  const accounts = await window.ethereum.request({ method: "eth_requestAccounts" });
  account = accounts[0];
  const chainHex = "0x" + (61999).toString(16);
  try {
    await window.ethereum.request({
      method: "wallet_switchEthereumChain",
      params: [{ chainId: chainHex }],
    });
  } catch (error) {
    if (error.code === 4902) {
      await window.ethereum.request({
        method: "wallet_addEthereumChain",
        params: [{
          chainId: chainHex,
          chainName: "GenLayer Studio",
          nativeCurrency: { name: "GEN", symbol: "GEN", decimals: 18 },
          rpcUrls: ["https://studio.genlayer.com/api"],
        }],
      });
    } else {
      throw error;
    }
  }
  return account;
}

async function judge() {
  const btn = $("judge-btn");
  const status = $("status");
  const topic = $("topic").value.trim();
  const a = $("argument-a").value.trim();
  const b = $("argument-b").value.trim();
  if (!topic || a.length < 20 || b.length < 20) {
    status.textContent = "Add a topic and two arguments of at least 20 characters each.";
    return;
  }
  btn.disabled = true;
  try {
    status.textContent = "Connecting wallet…";
    const address = await connectWallet();
    const client = createClient({ chain: studionet, account: address });
    status.textContent = "Estimating fees…";
    let fees;
    try {
      const est = await client.estimateTransactionFees({});
      if (est?.distribution) {
        fees = { distribution: est.distribution, feeValue: est.feeValue ?? est.fee_value };
      }
    } catch { /* fall through; writeContract may still accept defaults */ }
    status.textContent = "Submitting to GenLayer validators… (confirm in your wallet)";
    const hash = await client.writeContract({
      address: CONTRACT,
      functionName: "judge",
      args: [topic, a, b],
      value: 0n,
      ...(fees ? { fees } : {}),
    });
    status.innerHTML = `Transaction <a href="${EXPLORER}/tx/${hash}" target="_blank" rel="noopener">${hash}</a> submitted — validators are judging (1–2 min)…`;
    await client.waitForTransactionReceipt({
      hash, status: "ACCEPTED", retries: 60, interval: 5000,
    });
    status.textContent = "Verdict decided and stored on-chain. Refreshing…";
    await loadVerdicts();
  } catch (error) {
    status.textContent = `Failed: ${error.message}`;
  } finally {
    btn.disabled = false;
  }
}

$("judge-btn").addEventListener("click", judge);
$("refresh-btn").addEventListener("click", loadVerdicts);
loadVerdicts();
