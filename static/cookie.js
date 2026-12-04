//!!!!!!! Elements called in cookie.js that don't have correct name from index.html !!!!!!!
// returningDiv (div of the Returning or New Player screen) = returning-or-new
// usernameDiv (div of the Username Input screen) = entry-screen
// mainScreenDiv (div of the main game screen) = main-screen
//inputField (text box for entering player username) = name

//DOUBLE CHECK ALL CONST AND LETS TO MAKE SURE THEY MAKE SENSE


//Username Related Elements
const returningDiv = document.getElementById("returning-or-new");
const newPlayerButton = document.getElementById("newplayer");
const returningPlayerButton = document.getElementById("returningplayer");

const usernameDiv = document.getElementById("entry-screen");
const inputField = document.getElementById("player-name");
const usernameButton = document.getElementById("start-btn");
//const errorText = document.getElementById("ERRORTEXT");

const mainScreenDiv = document.getElementById("main-screen");
const canvas = document.getElementById("trace-canvas");
const gameCtx = canvas.getContext("2d");
const doneButton = document.getElementById("submit-score-btn");
const refImage = document.getElementById("photo-canvas");
const photoCtx = referenceImage.getContext("2d");


let returning = false;


newPlayerButton.addEventListener("click", () => {
  usernameDiv.style.display = "block";
  returningDiv.style.display = "none";
})


returningPlayerButton.addEventListener("click", () => {
  returning = true;
  usernameDiv.style.display = "block";
  returningDiv.style.display = "none";
})


//To submit username and begin playing
usernameButton.addEventListener("click", async () => {
  let newUsername = inputField.value;

  // Check database to see if username exists already
  let usernameCheck = await fetch("http://127.0.0.1:5000/api/has_user", {
    method: "POST",
    body: username
  });
  let data = await usernameCheck.json();

  // Allow through if new and not returning OR existing and returning
  // Store username and generated cookie info
  if ((!data["result"] && !returning) || (data["result"] && returning)) {
    const username = newUsername;
    usernameDiv.style.display = "none";
    mainScreenDiv.style.display = "block";
    const img = new Image();
    img.onload = () => {
      refImage.drawImage(img, 0, 0, canvas.width, canvas.height);
    }
    const getCookie = await fetch("http://127.0.0.1:5000/api/get_shape");
    const tempCookie = await getCookie.json();
    const cookieID = tempCookie["shape_id"];
    img.src = tempCookie["shape"];
  }
  // else errorText.textContext = "Invalid username";
})



//ACTUAL GAME
let time = 0;
let isCutting = false; 
let hasCut = false;
let lastX = 0;
let lastY = 0;

gameCtx.strokeStyle = "white";
gameCtx.lineWidth = 2;
gameCtx.lineCap = "round";


//Start cutting and start timer (10 min)
canvas.addEventListener("mousedown", async (e) => {
  if (!hasCut) {
    isCutting = true;
    lastX = e.offsetX;
    lastY = e.offsetY;  
    const start = performance.now();
    const timeoutID = setTimeout(() => { isCutting = false; hasCut = true; }, 600000);
  }
})


//As mouse moves, record shift and render a stroke for that movement
canvas.addEventListener("mousemove", async (e) => {
  if (!isCutting) return;
  gameCtx.beginPath();
  gameCtx.moveTo(lastX, lastY);
  gameCtx.lineTo(e.offsetX, e.offsetY);
  gameCtx.stroke();

  lastX = e.offsetX;
  lastY = e.offsetY;
})


// When mouse leaves play area, stop the run
canvas.addEventListener("mouseleave", async () => {
  clearTimeout(timeoutID);
  isCutting = false;
  hasCut = true;
  const accuracy = getAccuracy(gameCtx, refImage);
  const time = (performance.now() - start).toFixed(4);
})


//When mouse released, end cutting, prevent cutting this cookie again, and end timer
canvas.addEventListener("mouseup", async () => {
  clearTimeout(timeoutID);
  isCutting = false;
  hasCut = true;
  const accuracy = getAccuracy(gameCtx, refImage);
  const time = (performance.now() - start).toFixed(4);
})


// Get and submit cookie cutting score 
doneButton.addEventListener("click", async () => {
  if (hasCut) {
    //submit run to database
    hasCut = false;
    const submissionData = {
      name: username,
      accuracy: accuracy,
      time: time,
      shape_id: cookieID
    };
    const submission = await fetch("http://127.0.0.1:5000/api/submit", {
      method: "POST",
      body: JSON.stringify(submissionData)
    });
    const submissionMessage = submission.json();
  }
})


//CALL THESE TO GET GAME DATA
function getAccuracy(gameCtx, refImage) {
  const gameData = gameCtx.getImageData(0, 0, canvas.width, canvas.height).data;
  const refData = refImage.getImageData(0, 0, refImage.width, refImage.height).data;

  // Invert RGB of drawn shape for comparison
  for (let i = 0; i < gameData.length; i += 4) {
    gameData[i] = 255 - gameData[i];
    gameData[i + 1] = 255 - gameData[i + 1];
    gameData[i + 2] = 255 - gameData[i + 2];
  }

  // Calculate accuracy (4# decimal from 0-1)
  let totalDifference = 0;
  for (let i = 0; i < gameData.length; i++) {
    totalDifference += Math.abs(gameData[i] - refImage[i]);
  }
  const maxDifference = gameData.length * 255;
  const accuracy = (totalDifference / maxDifference).toFixed(4);
  return accuracy;
}

function getTime() {
  return randTime;
}


//start of website code
let current_name = "";


document.getElementById("loadBtn").addEventListener("click", async () => {
 const table = document.getElementById("myTable");


 try {
   const response = await fetch("http://192.168.110.146:5000/api/leaderboard");
   const data = await response.json();
  
   data.forEach(datapoint => {
     // Create a new row (<tr>)
     const row = document.createElement("tr");


     // Loop through object values to create cells (<td>)
     Object.values(datapoint).forEach(text => {
         const cell = document.createElement("td");
         cell.textContent = text; // Safely assign text content
         row.appendChild(cell);   // Add cell to the row
     });


     // Append the completed row to the table body
     tableBody.appendChild(row);
   });
 } catch (err) {
   document.getElementById("output").textContent = "Error: " + err.message;
 }
});



const form = document.getElementById('contactForm');
form.addEventListener('submit', (event) => {
   const API_URL = 'YOUR ENDPOINT HERE';
   event.preventDefault();
   const formData = new FormData(form);
   const name = formData.get("name");
  
   current_name = name;
   document.getElementById('logged_in').innerText = current_name;
});
//End of set up for website



