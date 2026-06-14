# 🚀 Clarity Startup Scripts

Quick way to start both backend and frontend servers at once.

---

## Quick Start

### macOS / Linux
```bash
cd /Users/spoorthiv/Desktop/clarity
./start.sh
```

### Windows
```bash
cd clarity
start.bat
```

---

## What the Script Does

✅ Validates project structure  
✅ Creates `.env` file if missing  
✅ Sets up Python virtual environment  
✅ Installs backend dependencies  
✅ Installs frontend dependencies  
✅ Starts FastAPI backend (port 8000)  
✅ Starts Next.js frontend (port 3000)  
✅ Opens both services in browser (optional)  

---

## Usage

### macOS / Linux (`start.sh`)

**Start both servers:**
```bash
./start.sh
```

**What you'll see:**
```
✓ Project structure valid
✓ Virtual environment created
✓ Backend dependencies installed
✓ Frontend dependencies installed
✓ Backend started (PID: 12345)
✓ Frontend started (PID: 12346)

✓ Both services are now running!

📍 OPEN THESE IN YOUR BROWSER:
   • Frontend:  http://localhost:3000
   • Backend:   http://localhost:8000
   • API Docs:  http://localhost:8000/docs

🛑 TO STOP:
   Press Ctrl+C to stop both services
```

**Stop services:**
Press `Ctrl+C` in the terminal running the script.

---

### Windows (`start.bat`)

**Start both servers:**
Double-click `start.bat` or run in command prompt:
```bash
start.bat
```

**What happens:**
- A new window opens for the backend
- A new window opens for the frontend
- Main window shows status

**Stop services:**
Close the backend and frontend windows, or close the main window.

---

## Features

### Auto-Installation
- Checks if dependencies are installed
- Installs only if needed
- Saves time on subsequent runs

### Validation
- Checks project structure
- Validates directory paths
- Creates `.env` if missing

### Error Handling
- Reports if services fail to start
- Shows log file locations
- Exits gracefully with error messages

### Logs
- Backend: `/tmp/clarity-backend.log`
- Frontend: `/tmp/clarity-frontend.log`
- Check logs if services fail

### Auto-Reload
- Backend reloads on code changes (Uvicorn `--reload`)
- Frontend hot-reloads (Next.js dev mode)

---

## Troubleshooting

### "Command not found: ./start.sh"
Make sure you have execute permissions:
```bash
chmod +x start.sh
./start.sh
```

### Backend won't start
1. Check Python version: `python3 --version` (need 3.11+)
2. Check logs: `cat /tmp/clarity-backend.log`
3. Try manual setup:
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

### Frontend won't start
1. Check Node version: `node --version` (need 18+)
2. Check logs: `cat /tmp/clarity-frontend.log`
3. Try manual setup:
```bash
cd frontend
npm install
npm run dev
```

### Port already in use
If port 8000 or 3000 is already in use:
1. Stop the script (Ctrl+C)
2. Find what's using the port:
   - macOS/Linux: `lsof -i :8000` or `lsof -i :3000`
   - Windows: `netstat -ano | findstr :8000`
3. Kill the process or change port in script

### .env file issues
1. Check file exists: `backend/.env`
2. Check has required variables (check `.env.example`)
3. For API keys: Edit `backend/.env` directly

---

## Manual Start (If Script Fails)

**Terminal 1 (Backend):**
```bash
cd backend
python3 -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

**Terminal 2 (Frontend):**
```bash
cd frontend
npm install
npm run dev -- --port 3000
```

Then open:
- Frontend: http://localhost:3000
- Backend: http://localhost:8000

---

## File Locations

| Item | Location |
|------|----------|
| Start script (macOS/Linux) | `./start.sh` |
| Start script (Windows) | `./start.bat` |
| Backend | `./backend/` |
| Frontend | `./frontend/` |
| Backend logs | `/tmp/clarity-backend.log` |
| Frontend logs | `/tmp/clarity-frontend.log` |
| Config | `backend/.env` |

---

## Environment Variables

The script auto-creates `backend/.env` from `.env.example`.

If you have real API keys:
1. Edit `backend/.env`
2. Add your keys for:
   - `ANTHROPIC_API_KEY`
   - `FIREBASE_*`
   - `PINECONE_*`
   - etc.

For development, placeholders are fine.

---

## Tips

✅ **Run from project root:** `cd /Users/spoorthiv/Desktop/clarity && ./start.sh`

✅ **Use separate terminals:** If on macOS/Linux, can run in 2 terminals:
```bash
# Terminal 1
cd backend && source venv/bin/activate && uvicorn main:app --reload

# Terminal 2
cd frontend && npm run dev
```

✅ **Check status:** While script runs:
- Backend: http://localhost:8000/health
- Frontend: http://localhost:3000 (should load)

✅ **Development workflow:**
1. Make code changes
2. Backend auto-reloads
3. Frontend hot-reloads
4. No need to restart

---

## Advanced Usage

### Custom Ports
Edit the script and change `--port 8000` or `--port 3000`:

**start.sh:**
```bash
uvicorn main:app --reload --port 8001  # Change 8000 to 8001
npm run dev -- --port 3001              # Change 3000 to 3001
```

### Skip Dependencies
If you know dependencies are installed:
```bash
# Edit script or just run commands directly
cd backend && source venv/bin/activate && uvicorn main:app --reload
# In another terminal
cd frontend && npm run dev
```

### Run in Background
**macOS/Linux:**
```bash
./start.sh &
# Returns to prompt, services run in background
# Use `fg` to bring back, `Ctrl+C` to stop
```

**Windows:**
Just close the main window after services start.

---

## What's Next?

After starting:
1. Open http://localhost:3000
2. Type a test query
3. See placeholder response
4. Read `PHASE_0_QUICKSTART.md` for next steps
5. Begin Phase 1 development

---

## Support

- Check script comments for details
- Review logs if services fail
- See `README.md` for project overview
- See `PHASE_0_QUICKSTART.md` for troubleshooting

---

**Clarity – Less noise. More understanding.**

Happy coding! 🚀
