# Social-Media-proj
^^^

## USER Guide
Users do not need to manually install anything to use this application.

Home page at Sketchatp2p.onrender.com

Users can register at Sketchatp2p.onrender.com/register
(This may take a minute, literally, if the page was previously inactive)

After registering, login in using the information from register page.

You will load into the workspace.
Another user must be online in order to communicate with them.
Press an active user's username to invite them to chat. If they accept, you will be connected through WEBRTC.

Use the color swatches and pixel slider, undo, redo, and clear to draw an image on the canvas.
You can place text underneath your image before you send it.
You are unable to send text without drawing an image first.

## Admin guide

Admins are added manually using MongoDB Atlas.
Admins can visit https://sketchat.onrender.com/auth/admin-login and use their account information to login.
Logging in takes you to the FastAPI page https://sketchat.onrender.com/docs.

If not accessed in this way this page is forbidden and not display.
Additionally, FastAPI commands that access other users' information requires an admin token and will be rejected.



## Will's guide on how to run the connected front/back environment locally (WORKS with DEVS only)

## Backend setup
```bash
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1  # Windows PowerShell
pip install -r requirements.txt
```
Create `backend/.env` (copy `.env.example`) and fill in:

MONGODB_URL=<your connection string>
JWT_SECRET=<Your generated secret>
```
Generate a secret with:
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```
**Never commit `.env`.** Share credentials privately, not through GitHub.

Your public (NETWORK) IP address must be added to Atlas under **Network Access**, or the
backend can't connect to the database.

Run the backend:
```bash
uvicorn app:app --reload --port 8000
```
API docs are at http://localhost:8000/docs

## Frontend setup
```bash
cd frontend
npm install
npm run dev
```

The app runs at http://localhost:5173. The backend only allows requests
from this address EXCLUSIVELY, so make sure nothing else is using port 5173.

## Testing
1. Start both servers (backend and frontend, in separate terminals).
2. press f12, go to console and run 
```fetch("http://localhost:8000/docs").then(r => console.log("Connected! Status:", r.status)).catch(e => console.log("Not connected:", e)).```
3. Console will demonstrate front and backend connection

## Troubleshooting
- **PowerShell blocks npm or venv activation:** run
  using cmd prompt
- **CORS error in the browser console:** the frontend isn't on port 5173,
  or the backend isn't running.
- **Backend crashes with "Field required":** `backend/.env` is missing or
  incomplete.
- **Requests hang:** your IP isn't allowed in Atlas Network Access.

