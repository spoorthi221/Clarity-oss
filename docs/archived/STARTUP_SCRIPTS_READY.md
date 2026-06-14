# ✅ Startup Scripts Complete!

## 🎉 What You Now Have

I've created **startup scripts** to run both backend and frontend with a **single command**:

### Files Created
- **`start.sh`** (7.8 KB) – macOS/Linux startup script
- **`start.bat`** (4.9 KB) – Windows startup script
- **`START_SCRIPTS.md`** (5.8 KB) – Complete documentation
- **`STARTUP_QUICK_GUIDE.txt`** – Quick reference

---

## 🚀 How to Use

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

That's it! One command starts everything.

---

## ✨ What the Scripts Do

✅ **Validate** project structure  
✅ **Create** `.env` file if missing  
✅ **Set up** Python virtual environment  
✅ **Install** backend dependencies (FastAPI, etc.)  
✅ **Install** frontend dependencies (React, Next.js, etc.)  
✅ **Start** FastAPI backend on port 8000  
✅ **Start** Next.js frontend on port 3000  
✅ **Show** URLs to visit  
✅ **Report** any errors clearly  

---

## 📖 After Script Runs

The script will display:
```
✓ Both services are now running!

📍 OPEN THESE IN YOUR BROWSER:
   • Frontend:  http://localhost:3000
   • Backend:   http://localhost:8000
   • API Docs:  http://localhost:8000/docs

🛑 TO STOP:
   Press Ctrl+C to stop both services
```

---

## 🎯 Features

| Feature | Description |
|---------|-------------|
| **One Command** | Start both services with a single script |
| **Auto-Install** | Dependencies installed only if needed |
| **Validation** | Checks project structure before starting |
| **Error Reporting** | Clear messages if anything goes wrong |
| **Auto-Reload** | Backend and frontend reload on code changes |
| **Logs** | Check `/tmp/clarity-*.log` if issues occur |

---

## 📋 Script Details

### `start.sh` (macOS/Linux)
- 330+ lines of well-commented bash
- Creates Python venv
- Installs pip requirements
- Starts backend with Uvicorn
- Starts frontend with npm
- Traps Ctrl+C to cleanup both processes
- Shows clear status messages

### `start.bat` (Windows)
- Creates Python venv
- Installs pip requirements
- Starts backend in new window
- Starts frontend in new window
- Shows clear status messages
- Close windows to stop services

---

## 🛑 To Stop Services

**macOS/Linux:**
```
Press Ctrl+C in the terminal
```

**Windows:**
```
Close the backend and frontend windows
```

---

## 🆘 Troubleshooting

### "Permission denied" on macOS/Linux
```bash
chmod +x start.sh
./start.sh
```

### Backend won't start
1. Check Python version: `python3 --version` (need 3.11+)
2. Check logs: `cat /tmp/clarity-backend.log`
3. Manual fallback:
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

### Frontend won't start
1. Check Node version: `node --version` (need 18+)
2. Check logs: `cat /tmp/clarity-frontend.log`
3. Manual fallback:
```bash
cd frontend
npm install
npm run dev
```

### Port already in use
Kill the process using the port:
```bash
# macOS/Linux - check what's using port 8000
lsof -i :8000
lsof -i :3000

# Windows - check what's using port 8000
netstat -ano | findstr :8000
```

---

## 🎓 Manual Alternative (If Script Fails)

**Terminal 1:**
```bash
cd /Users/spoorthiv/Desktop/clarity/backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

**Terminal 2:**
```bash
cd /Users/spoorthiv/Desktop/clarity/frontend
npm install
npm run dev -- --port 3000
```

Then open:
- Frontend: http://localhost:3000
- Backend: http://localhost:8000

---

## 📍 File Locations

| Item | Path |
|------|------|
| Main startup script | `./start.sh` |
| Windows startup | `./start.bat` |
| Documentation | `./START_SCRIPTS.md` |
| Quick guide | `./STARTUP_QUICK_GUIDE.txt` |
| Backend logs | `/tmp/clarity-backend.log` |
| Frontend logs | `/tmp/clarity-frontend.log` |

---

## 💡 Tips

✅ **First run takes longer** (installing dependencies)  
✅ **Subsequent runs are fast** (dependencies cached)  
✅ **Code changes auto-reload** (backend & frontend)  
✅ **No manual restarting needed** (Uvicorn & Next.js handle it)  
✅ **Check logs if stuck** (`/tmp/clarity-*.log`)  

---

## 🚀 Next Steps

1. **Run the script:**
   ```bash
   ./start.sh
   ```

2. **Open in browser:**
   - http://localhost:3000 (Frontend)
   - http://localhost:8000/docs (API Docs)

3. **Start developing:**
   - Edit code
   - Services auto-reload
   - Refresh browser
   - Done!

---

## 📚 Related Files

- **START_SCRIPTS.md** – Full documentation with examples
- **STARTUP_QUICK_GUIDE.txt** – Quick reference
- **PHASE_0_QUICKSTART.md** – Original setup guide (still useful)
- **README.md** – Project overview

---

## Summary

| Aspect | Status |
|--------|--------|
| ✅ Startup script (macOS/Linux) | `start.sh` |
| ✅ Startup script (Windows) | `start.bat` |
| ✅ Documentation | `START_SCRIPTS.md` |
| ✅ Quick reference | `STARTUP_QUICK_GUIDE.txt` |
| ✅ One-command startup | Ready! |
| ✅ Auto-dependency installation | Yes |
| ✅ Error handling | Yes |
| ✅ Auto-reload on changes | Yes |

---

## 🎉 You're Ready!

```bash
cd /Users/spoorthiv/Desktop/clarity
./start.sh
```

Then open: **http://localhost:3000** 🚀

---

**Clarity – Less noise. More understanding.**

Happy coding! 💪
