"use strict";

const $ = (id) => document.getElementById(id);
const suits = { clubs: "♣", diamonds: "♦", hearts: "♥", spades: "♠" };
const rank = (n) => ({ 11: "J", 12: "Q", 13: "K", 14: "A" }[n] || String(n));
const signed = (n) => n > 0 ? "+" + n : String(n).replace("-", "−");

function element(tag, text, className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  return node;
}

function cards(row, values, count) {
  row.replaceChildren();
  for (let i = 0; i < count; i++) {
    const card = values?.[i];
    const tile = element("div", "", "card");
    tile.setAttribute("role", "img");
    if (card) {
      tile.classList.add(card.suit);
      tile.append(rank(card.rank), element("span", suits[card.suit]));
      tile.setAttribute("aria-label", rank(card.rank) + " of " + card.suit);
    } else {
      tile.classList.add(values ? "empty" : "back");
      tile.setAttribute("aria-label", values ? "Undealt" : "Hidden card");
    }
    row.append(tile);
  }
}

function seat(state, i) {
  const panel = i === 0 ? $("human") : element("div", "", "seat");
  if (i !== 0) {
    panel.id = i === 1 ? "opponent" : "opponent-" + i;
    panel.append(element("div", "", "name"), element("div", "", "cards"),
      element("div", "", "position"));
    $("opponents").append(panel);
  }
  panel.classList.toggle("active", state.actor === i);
  panel.querySelector(".name").replaceChildren(
    state.labels[i], element("span", state.stacks[i], "stack")
  );
  const position = panel.querySelector(".position");
  const count = state.labels.length;
  const small = (state.button + (count === 2 ? 0 : 1)) % count;
  const blind = i === small ? "SB" : i === (small + 1) % count ? "BB" : "";
  position.textContent = blind;
  if (state.button === i) position.prepend(element("span", "D", "dealer"));
  if (!state.result) position.append((blind ? " · " : "") + state.bets[i] + " in");
  else if (!state.stacks[i]) position.append(blind ? " · Out" : "Out");
  cards(panel.querySelector(".cards"), i === 0 ? state.hole : state.result?.revealed[i], 2);
}

function describe(action, labels) {
  const verb = {
    fold: "folded", check: "checked", call: "called", bet: "bet", raise: "raised to"
  }[action.kind];
  return labels[action.seat] + " " + verb + (action.amount ? " " + action.amount : "");
}

function describeHand({ category, tiebreakers }) {
  const ranks = tiebreakers.map(rank);
  const [first, second] = ranks;
  switch (category) {
    case "One pair": return `Pair of ${first}s · ${ranks.slice(1).join(" ")} kickers`;
    case "Two pair": return `Two pair, ${first}s and ${second}s · ${ranks[2]} kicker`;
    case "Three of a kind": return `Three ${first}s · ${ranks.slice(1).join(" ")} kickers`;
    case "Four of a kind": return `Four ${first}s · ${second} kicker`;
    case "Full house": return `Full house, ${first}s over ${second}s`;
    case "Straight":
    case "Straight flush": return category + ", " + first + " high";
    default: return category + " (" + ranks.join(" ") + ")";
  }
}

function showResult({ result, labels, stacks, hand_id, continuation }) {
  const winner = result.winners[0];
  const multiple = result.winners.length > 1;
  const outcome = winner === 0 ? "You win" : labels[winner] + " wins";
  const reason = result.reason === "fold" ? " by fold" : " · " + result.values[winner].category;
  const finished = continuation === "play_again";
  if (multiple) {
    const tied = result.winners.every(i => result.values[i].category === result.values[winner].category &&
      result.values[i].tiebreakers.join() === result.values[winner].tiebreakers.join());
    $("status").textContent = tied ? "Split pot" + reason : "Multiple pot winners";
  } else {
    const soleSurvivor = stacks.filter(Boolean).length === 1;
    $("status").textContent = outcome + (soleSurvivor ? " the match" : "") + reason;
  }
  if (!stacks[0]) $("status").append(" · You're out");
  $("continue").textContent = finished ? "Play again" : "Next hand";
  $("continue").onclick = () => submitAction({ hand_id, kind: continuation }, "/api/continue");
  labels.forEach((label, i) => {
    const value = result.values[i];
    const line = element("p", "");
    line.append(
      element("strong", label + " · " + stacks[i] + " (" + signed(result.net[i]) + ")"),
      element("span", "Payout " + result.payouts[i] + " · Refund " + result.refunds[i])
    );
    if (value) line.append(element("span", describeHand(value), "hand"));
    $("result").append(line);
  });
}

function showControls(decision, available) {
  const { decision_id, kinds, call_cost, min_target, max_target } = decision;
  $("status").textContent = "Your turn" + (call_cost ? " · " + call_cost + " to call" : "");
  $("primary").replaceChildren();
  for (const [kind, text] of [["fold", "Fold"], ["call", "Call " + call_cost], ["check", "Check"]]) {
    if (!kinds.includes(kind)) continue;
    const button = element("button", text);
    button.type = "button";
    button.id = kind;
    button.onclick = () => submitAction({ decision_id, kind });
    $("primary").append(button);
  }

  const kind = kinds.find((name) => name === "bet" || name === "raise");
  $("wager").hidden = !kind;
  $("controls").onsubmit = null;
  if (!kind) return;
  const label = kind === "bet" ? "Bet" : "Raise to";
  const amount = $("amount");
  const fixed = min_target === max_target;
  const amountLabel = $("wager").querySelector("label");
  amountLabel.textContent = label;
  for (const field of [amountLabel, amount, $("min"), $("all")]) field.hidden = fixed;
  $("all").textContent = max_target === available ? "All-in" : "Max";
  $("bounds").textContent = fixed ? "Legal total " + min_target : "Legal total " + min_target + "–" + max_target;
  function edit() {
    const value = Number(amount.value);
    const valid = /^\d+$/.test(amount.value) && value >= min_target && value <= max_target;
    $("submit").textContent = valid ? label + " " + value : label;
    amount.setAttribute("aria-invalid", String(!valid));
    $("error").textContent = valid ? "" :
      "“" + amount.value + "” is invalid. Enter whole chips from " + min_target + " to " + max_target + ".";
    return valid;
  }
  function fill(value) {
    amount.value = value;
    edit();
  }
  fill(min_target);
  amount.oninput = edit;
  $("min").onclick = () => fill(min_target);
  $("all").onclick = () => fill(max_target);
  $("controls").onsubmit = (event) => {
    event.preventDefault();
    if (edit()) submitAction({ decision_id, kind, amount: Number(amount.value) });
    else amount.focus();
  };
}

let lastResult;

function updateSetup() {
  const individual = $("individual").checked;
  $("shared").hidden = $("chips").disabled = individual;
  $("stacks").hidden = !individual;
  const count = Number($("players").value);
  const stacks = $("stacks");
  while (stacks.childElementCount > count) stacks.lastElementChild.remove();
  while (stacks.childElementCount < count) {
    const i = stacks.childElementCount;
    const label = element("label", i ? "AI " + i : "You");
    const input = $("chips").cloneNode();
    input.id = "stack-" + i;
    input.removeAttribute("name");
    label.append(input);
    stacks.append(label);
  }
  for (const input of stacks.querySelectorAll("input")) input.disabled = !individual;
  const blindsOff = !$("blind_interval").valueAsNumber;
  $("small_blind_step").disabled = $("big_blind_step").disabled = blindsOff;
  $("ante_step").disabled = !$("ante_interval").valueAsNumber;
}

function restoreSetup({ stacks, ...options }) {
  $("players").value = stacks.length;
  $("chips").value = stacks[0];
  $("individual").checked = stacks.some(value => value !== stacks[0]);
  for (const [key, value] of Object.entries(options)) $(key).value = value;
  updateSetup();
  stacks.forEach((value, i) => $("stack-" + i).value = value);
  $("schedule").open = Boolean(options.blind_interval || options.ante_interval);
}

function showLobby(setup) {
  $("game").hidden = true;
  $("lobby").hidden = false;
  $("home").hidden = setup;
  $("version").hidden = setup;
  $("setup").hidden = !setup;
  $("resume").hidden = !lastResult;
  $("setup-error").textContent = "";
  $(setup ? "players" : "start").focus();
}

function render(state) {
  lastResult = state.result ? state : null;
  if (state.screen === "home") return showLobby(false);
  $("lobby").hidden = true;
  $("game").hidden = false;
  $("menu").hidden = !state.result;
  $("number").textContent = "Hand " + state.hand_number;
  $("mode").textContent = state.limit.replace("_", " ");
  $("ante-display").hidden = !state.ante;
  $("ante-display").textContent = "Ante " + state.ante;
  $("street").textContent = state.street;
  $("blinds").textContent = state.blinds.join(" / ");
  $("pot").replaceChildren(state.result ? "Contested pot" : "Pot", element("b", state.pot));
  cards($("board"), state.board, 5);
  seat(state, 0);
  $("opponents").replaceChildren();
  $("game").classList.toggle("multi", state.labels.length > 2);
  for (let i = 1; i < state.labels.length; i++) seat(state, i);
  $("history").replaceChildren();
  $("history").scrollTop = 0;
  for (const [i, action] of state.actions.entries()) {
    const newStreet = action.street !== state.actions[i - 1]?.street;
    if (i) $("history").append(newStreet ? "  /  " : " · ");
    if (newStreet) $("history").append(element("b", action.street + " "));
    $("history").append(describe(action, state.labels));
  }
  $("error").textContent = "";
  $("bounds").textContent = "";
  $("result").replaceChildren();
  $("continue").hidden = !state.result;
  $("controls").hidden = !state.decision;
  if (state.result) {
    restoreSetup(state.setup);
    showResult(state);
  } else {
    showControls(state.decision, state.stacks[0] + state.bets[0]);
  }
}

function disableControls(disabled) {
  $("continue").disabled = disabled;
  $("menu").disabled = disabled;
  for (const field of $("setup").elements) field.disabled = disabled;
  if (!disabled) updateSetup();
  for (const field of $("controls").elements) field.disabled = disabled;
}

function disconnected() {
  disableControls(true);
  $("lobby").hidden = true;
  $("game").hidden = false;
  $("status").textContent = "Connection lost";
  $("error").textContent = "Check the current hand before acting again.";
  $("refresh").hidden = false;
  $("refresh").focus();
}

async function refreshState() {
  disableControls(true);
  $("refresh").hidden = true;
  $("error").textContent = "";
  $("status").textContent = "Loading hand…";
  try {
    const response = await fetch("/api/state", { signal: AbortSignal.timeout(10000) });
    if (!response.ok) throw new Error();
    render(await response.json());
    disableControls(false);
  } catch {
    disconnected();
  }
}

async function submitAction(move, endpoint = "/api/action") {
  if ($("submit").disabled) return;
  const previous = $("status").textContent;
  disableControls(true);
  $("error").textContent = "";
  $("status").textContent = endpoint === "/api/action" ? "Resolving hand…" : "Dealing…";
  $("setup-error").textContent = "";
  try {
    const response = await fetch(endpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Request-Token": document.querySelector('meta[name="request-token"]').content,
      },
      body: JSON.stringify(move),
      signal: AbortSignal.timeout(10000),
    });
    if (response.status === 409) return refreshState();
    const data = await response.json();
    if (response.status === 400) {
      $("status").textContent = previous;
      const correction = move.amount ? " Tried " + move.amount + ". " + $("bounds").textContent : "";
      if ($("lobby").hidden) {
        $("error").textContent = data.error + correction;
      } else {
        const field = $(data.field);
        if (field?.closest("details")) $("schedule").open = true;
        const name = field?.labels?.[0]?.firstChild.textContent.trim();
        $("setup-error").textContent = (name ? name + " · " : "") + data.error;
        disableControls(false);
        field?.focus();
        return;
      }
    } else {
      if (!response.ok) throw new Error();
      render(data);
    }
    disableControls(false);
    if (!$("game").hidden) $("status").focus({ preventScroll: true });
  } catch {
    disconnected();
  }
}

// A fast response can put the next decision under a second click.
document.querySelector(".panel").addEventListener("click", (event) => {
  if (event.detail > 1 && event.target.matches("button")) {
    event.preventDefault();
    event.stopPropagation();
  }
}, true);
$("refresh").onclick = refreshState;
$("start").onclick = () => showLobby(true);
$("back").onclick = $("menu").onclick = () => showLobby(false);
$("resume").onclick = () => render(lastResult);
$("setup").oninput = () => {
  $("setup-error").textContent = "";
  updateSetup();
};
$("chips").oninput = () => {
  for (const input of $("stacks").querySelectorAll("input")) input.value = $("chips").value;
};
$("setup").onsubmit = (event) => {
  event.preventDefault();
  const options = {};
  for (const [name, value] of new FormData($("setup"))) {
    options[name] = name === "limit" ? value : Number(value);
  }
  if ($("individual").checked) {
    options.stacks = Array.from($("stacks").querySelectorAll("input"), input => input.valueAsNumber);
  }
  if (lastResult) options.hand_id = lastResult.hand_id;
  submitAction(options, "/api/start");
};
refreshState();
