const DEFAULT_API = "https://ac8ewwkex4.execute-api.ap-south-1.amazonaws.com/prod/feedback";
let apiBase = localStorage.getItem("uc06_api_url") || DEFAULT_API;
document.getElementById("apiUrlInput").value = apiBase;

function updateVersionBadge(version) {
  const el = document.getElementById("activeVersionText");
  el.textContent = version || "v1.0.0";
  el.className = (version && version.startsWith("v2"))
    ? "text-amber-400 font-bold"
    : "text-sky-400 font-bold";
}

async function loadFeedback() {
  const listEl = document.getElementById("feedbackList");
  listEl.innerHTML = '<p class="text-slate-400">Loading feedback from API Gateway...</p>';
  try {
    const res = await fetch(apiBase);
    const version = res.headers.get("X-App-Version") || "v1.0.0";
    updateVersionBadge(version);
    if (!res.ok) throw new Error("HTTP " + res.status);
    const data = await res.json();
    const items = data.data || [];
    if (items.length === 0) {
      listEl.innerHTML = '<p class="text-slate-500">No feedback submitted yet. Post the first review on the left!</p>';
      return;
    }
    listEl.innerHTML = "";
    items.forEach(function (item) {
      const card = document.createElement("div");
      card.className = "bg-slate-950 border border-slate-800 rounded-xl p-4 flex justify-between items-start gap-4";

      const left = document.createElement("div");
      const top = document.createElement("div");
      top.className = "flex items-center gap-2 flex-wrap";

      const nameSpan = document.createElement("span");
      nameSpan.className = "font-semibold text-white";
      nameSpan.textContent = item.student_name || "Anonymous";

      const courseSpan = document.createElement("span");
      courseSpan.className = "text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300";
      courseSpan.textContent = item.course_code || "IT317E";

      const verSpan = document.createElement("span");
      verSpan.className = "text-xs px-2 py-0.5 rounded bg-sky-950 text-sky-300 border border-sky-800 font-mono";
      verSpan.textContent = item.version || version;

      top.append(nameSpan, courseSpan, verSpan);

      const rateP = document.createElement("p");
      rateP.className = "text-amber-400 text-xs mt-1 font-semibold";
      rateP.textContent = "Rating: " + item.rating + " / 5";

      const commentP = document.createElement("p");
      commentP.className = "text-slate-300 mt-1";
      commentP.textContent = item.comment || "";

      left.append(top, rateP, commentP);

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "text-xs text-rose-400 hover:text-rose-300";
      delBtn.textContent = "Delete";
      delBtn.onclick = function () {
        deleteFeedback(item.feedback_id);
      };

      card.append(left, delBtn);
      listEl.appendChild(card);
    });
  } catch (err) {
    document.getElementById("activeVersionText").textContent = "Error";
    document.getElementById("activeVersionText").className = "text-rose-400 font-bold";
    listEl.innerHTML = '<p class="text-rose-400">Failed to connect: ' + err.message + "</p>";
  }
}

async function submitFeedback() {
  const student_name = document.getElementById("studentName").value.trim() || "Anonymous";
  const course_code = document.getElementById("courseSelect").value;
  const rating = parseInt(document.getElementById("ratingSelect").value, 10);
  const comment = document.getElementById("commentInput").value.trim();
  if (!comment) return alert("Please enter a comment before posting.");
  try {
    const res = await fetch(apiBase, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        student_name: student_name,
        course_code: course_code,
        rating: rating,
        comment: comment
      })
    });
    const version = res.headers.get("X-App-Version");
    if (version) updateVersionBadge(version);
    if (!res.ok) throw new Error("HTTP " + res.status);
    document.getElementById("commentInput").value = "";
    await loadFeedback();
  } catch (err) {
    alert("Submit failed: " + err.message);
  }
}

async function deleteFeedback(id) {
  try {
    const res = await fetch(apiBase + "/" + id, { method: "DELETE" });
    if (!res.ok) throw new Error("HTTP " + res.status);
    await loadFeedback();
  } catch (err) {
    alert("Delete failed: " + err.message);
  }
}

async function runTrafficBurst(totalRequests) {
  let v1 = 0, v2 = 0, errs = 0;
  function updateBars() {
    const done = v1 + v2 + errs || 1;
    document.getElementById("v1Count").textContent = v1 + " (" + Math.round((v1 / done) * 100) + "%)";
    document.getElementById("v2Count").textContent = v2 + " (" + Math.round((v2 / done) * 100) + "%)";
    document.getElementById("errCount").textContent = errs + " (" + Math.round((errs / done) * 100) + "%)";
    document.getElementById("v1Bar").style.width = ((v1 / totalRequests) * 100) + "%";
    document.getElementById("v2Bar").style.width = ((v2 / totalRequests) * 100) + "%";
    document.getElementById("errBar").style.width = ((errs / totalRequests) * 100) + "%";
  }

  const batchSize = 3;
  for (let i = 0; i < totalRequests; i += batchSize) {
    const batch = [];
    for (let j = i; j < Math.min(i + batchSize, totalRequests); j++) {
      batch.push((async function () {
        try {
          const res = await fetch(apiBase + "?t=" + Math.random());
          const ver = res.headers.get("X-App-Version") || "";
          if (!res.ok) {
            errs++;
          } else if (ver.startsWith("v2")) {
            v2++;
            updateVersionBadge(ver);
          } else {
            v1++;
            if (ver) updateVersionBadge(ver);
          }
        } catch (e) {
          errs++;
        }
        updateBars();
      })());
    }
    await Promise.all(batch);
    await new Promise(function (r) { setTimeout(r, 150); });
  }
}

document.getElementById("connectBtn").addEventListener("click", function () {
  const val = document.getElementById("apiUrlInput").value.trim().replace(/\/$/, "");
  if (!val) return alert("Please enter a valid API Gateway URL.");
  apiBase = val;
  localStorage.setItem("uc06_api_url", apiBase);
  loadFeedback();
});
document.getElementById("burst20Btn").addEventListener("click", function () { runTrafficBurst(20); });
document.getElementById("burst50Btn").addEventListener("click", function () { runTrafficBurst(50); });
document.getElementById("submitBtn").addEventListener("click", submitFeedback);
document.getElementById("refreshBtn").addEventListener("click", loadFeedback);

loadFeedback();