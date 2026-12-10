const returningDiv = document.getElementById("returning-or-new");
const newPlayerButton = document.getElementById("newplayer");
const returningPlayerButton = document.getElementById("returningplayer");

const usernameDiv = document.getElementById("entry-screen");
const entryTitle = document.getElementById("entry-title");
const entrySubtitle = document.getElementById("entry-subtitle");
const entryForm = document.getElementById("entry-form");
const inputField = document.getElementById("player-name");
const usernameButton = document.getElementById("start-btn");
const errorText = document.getElementById("entry-status");
const backButton = document.getElementById("back-btn");

const mainScreenDiv = document.getElementById("main-screen");
const welcomeHeader = document.getElementById("welcome-header");
const timerDisplay = document.getElementById("timer-display");
const accuracyDisplay = document.getElementById("accuracy-display");
const scoreDisplay = document.getElementById("score-display");
const gameStatus = document.getElementById("game-status");

const canvas = document.getElementById("trace-canvas");
const gameCtx = canvas.getContext("2d");
const doneButton = document.getElementById("submit-score-btn");
const resetButton = document.getElementById("reset-btn");
const refImage = document.getElementById("photo-canvas");
const photoCtx = refImage.getContext("2d");

let returning = false;
let username = "";
let cookieID = null;

let time = 0;
let accuracy = 0;
let start = 0;
let timeoutID = null;
let timerInterval = null;
let isCutting = false;
let hasCut = false;
let lastX = 0;
let lastY = 0;

function openEntryScreen(isReturning) {
  returning = isReturning;
  errorText.textContent = "";
  errorText.classList.remove("error");
  inputField.value = "";

  if (returning) {
    entryTitle.textContent = "Welcome Back!";
    entrySubtitle.textContent = "Enter your existing player name.";
    inputField.placeholder = "Your existing name";
  } else {
    entryTitle.textContent = "New Player";
    entrySubtitle.textContent = "Choose a new name to begin. Trace the cookie outline as fast and accurately as you can!";
    inputField.placeholder = "Create a new name";
  }

  returningDiv.classList.add("hidden");
  usernameDiv.classList.remove("hidden");
  inputField.focus();
}
newPlayerButton.addEventListener("click", () => openEntryScreen(false));
returningPlayerButton.addEventListener("click", () => openEntryScreen(true));


if (backButton) {
  backButton.addEventListener("click", () => {
    errorText.textContent = "";
    errorText.classList.remove("error");
    usernameDiv.classList.add("hidden");
    returningDiv.classList.remove("hidden");
  });
}

async function handleUsernameSubmit(e) {
  if (e) e.preventDefault();
  const newUsername = inputField.value.trim();

  if (!newUsername) {
    errorText.textContent = "Please enter a name first.";
    errorText.classList.add("error");
    return;
  }

  usernameButton.disabled = true;
  errorText.textContent = "Checking database...";
  errorText.classList.remove("error");

  try {
    let usernameCheck = await fetch("http://10.0.30.3:5000/api/has_user", {
      method: "POST",
      headers: {
          "Content-Type": "application/json",
          "Accept": "application/json"
      },
      body: JSON.stringify({"name": newUsername})
    });
    let data = await usernameCheck.json();
    const userExists = Boolean(data["result"]);

    if ((!userExists && !returning) || (userExists && returning)) {
      username = newUsername;
      if (welcomeHeader) welcomeHeader.textContent = `Player: ${username}`;
      usernameDiv.classList.add("hidden");
      mainScreenDiv.classList.remove("hidden");

      const img = new Image();
      img.crossOrigin = "anonymous";
      img.onload = () => {
        photoCtx.clearRect(0, 0, refImage.width, refImage.height);
        photoCtx.drawImage(img, 0, 0, canvas.width, canvas.height);
      };
      const getCookie = await fetch("http://10.0.30.3:5000/api/get_shape");
      const tempCookie = await getCookie.json();
      cookieID = tempCookie["shape_id"];
      img.src = tempCookie["shape"];
    } else if (userExists && !returning) {
      const randomNum = Math.floor(100 + Math.random() * 900);
      errorText.textContent = `"${newUsername}" is already in use. Try a variation like "${newUsername}_${randomNum}".`;
      errorText.classList.add("error");
    } else if (!userExists && returning) {
      errorText.textContent = `No player found named "${newUsername}". Check your spelling or go back and select New Player.`;
      errorText.classList.add("error");
    }
  } catch (error) {
    console.error("Server error:", error);
    errorText.textContent = "Could not connect to the game server.";
    errorText.classList.add("error");
  } finally {
    usernameButton.disabled = false;
  }
}

if (entryForm) {
  entryForm.addEventListener("submit", handleUsernameSubmit);
} else {
  usernameButton.addEventListener("click", handleUsernameSubmit);
}

gameCtx.strokeStyle = "white";
gameCtx.lineWidth = 2;
gameCtx.lineCap = "round";

canvas.addEventListener("mousedown", (e) => {
  if (!hasCut) {
    isCutting = true;
    lastX = e.offsetX;
    lastY = e.offsetY;
    start = performance.now();
    if (gameStatus) gameStatus.textContent = "Tracing... keep holding until finished!";

    timerInterval = setInterval(() => {
      if (timerDisplay) {
        timerDisplay.textContent = `${((performance.now() - start) / 1000).toFixed(4)}s`;
      }
    }, 50);

    timeoutID = setTimeout(() => {
      endCut();
    }, 600000);
  }
});

canvas.addEventListener("mousemove", (e) => {
  if (!isCutting) return;
  gameCtx.beginPath();
  gameCtx.moveTo(lastX, lastY);
  gameCtx.lineTo(e.offsetX, e.offsetY);
  gameCtx.stroke();

  lastX = e.offsetX;
  lastY = e.offsetY;
});

canvas.addEventListener("mouseleave", () => {
  if (isCutting) endCut();
});

canvas.addEventListener("mouseup", () => {
  if (isCutting) endCut();
});

function endCut() {
  clearTimeout(timeoutID);
  clearInterval(timerInterval);
  isCutting = false;
  hasCut = true;
  accuracy = getAccuracy(gameCtx, photoCtx);
  time = ((performance.now() - start) / 1000).toFixed(4);

  if (timerDisplay) timerDisplay.textContent = `${time}s`;
  if (accuracyDisplay) accuracyDisplay.textContent = `${(accuracy * 100).toFixed(2)}%`;
  if (gameStatus) gameStatus.textContent = "Run finished! Submit your score or reset trace.";
  doneButton.disabled = false;
}

if (resetButton) {
  resetButton.addEventListener("click", () => {
    clearTimeout(timeoutID);
    clearInterval(timerInterval);
    isCutting = false;
    hasCut = false;
    time = 0;
    accuracy = 0;
    gameCtx.clearRect(0, 0, canvas.width, canvas.height);
    if (timerDisplay) timerDisplay.textContent = "0.0000s";
    if (accuracyDisplay) accuracyDisplay.textContent = "100%";
    if (gameStatus) gameStatus.textContent = "Click and drag along the shape outline to start tracing!";
    doneButton.disabled = true;
  });
}

doneButton.addEventListener("click", async () => {
  if (hasCut) {
    hasCut = false;
    doneButton.disabled = true;
    const submissionData = {
      name: username,
      accuracy: accuracy,
      time: time,
      shape_id: cookieID
    };
    const submission = await fetch("http://10.0.30.3:5000/api/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(submissionData)
    });
    const submissionMessage = await submission.json();
    if (gameStatus) gameStatus.textContent = submissionMessage.message || "Score submitted!";
    if (scoreDisplay && submissionMessage.score !== undefined) {
      scoreDisplay.textContent = submissionMessage.score;
    }
  }
});
function getAccuracy(gameCtx, photoCtx) {
  const gameData = gameCtx.getImageData(0, 0, canvas.width, canvas.height).data;
  const refData = photoCtx.getImageData(0, 0, refImage.width, refImage.height).data;

  for (let i = 0; i < gameData.length; i += 4) {
    gameData[i] = 255 - gameData[i];
    gameData[i + 1] = 255 - gameData[i + 1];
    gameData[i + 2] = 255 - gameData[i + 2];
  }

  let totalDifference = 0;
  for (let i = 0; i < gameData.length; i++) {
    totalDifference += Math.abs(gameData[i] - refData[i]);
  }
  const maxDifference = gameData.length * 255;
  const accuracy = (totalDifference / maxDifference).toFixed(4);
  return accuracy;
}
const leaderboardBody = document.getElementById("leaderboard-body");

async function loadLeaderboard() {
  try {
    const response = await fetch("http://192.168.110.146:5000/api/leaderboard");
    const scores = await response.json();

    leaderboardBody.innerHTML = "";

    if (!scores || scores.length === 0) {
      leaderboardBody.innerHTML = `<tr><td colspan="3">No scores yet!</td></tr>`;
      return;
    }

    scores.forEach((entry, index) => {
      const row = document.createElement("tr");
      row.innerHTML = `
        <td>${index + 1}</td>
        <td>${entry.name}</td>
        <td>${entry.score}</td>
      `;
      leaderboardBody.appendChild(row);
    });
  } catch (error) {
    console.error("Leaderboard error:", error);
    leaderboardBody.innerHTML = `<tr><td colspan="3">Could not load leaderboard.</td></tr>`;
  }
}
