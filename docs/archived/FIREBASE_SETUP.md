# Firebase Configuration Guide

## ✅ What Was Set Up

I've configured your Firebase project for Clarity:

- **Project ID:** `clarity-c6def`
- **Web Config:** Added to `backend/.env` and `frontend/lib/firebase.ts`
- **Backend Admin SDK:** Placeholder for service account (add later)
- **Frontend Web SDK:** Ready to use

---

## 📍 Files Updated

### Backend Configuration
- File: `backend/.env`
- Contains: Firebase web config (frontend accessible)
- Also contains: Placeholders for service account keys

### Frontend Configuration
- File: `frontend/lib/firebase.ts`
- Imports Firebase services (Auth, Firestore, Storage)
- Reads config from environment variables
- Ready to use with `import { auth, db, storage } from '@/lib/firebase'`

---

## 🔐 Security Notes

### Web Config (Public - Safe to Share)
These are in your `.env` and `frontend/lib/firebase.ts`:
```
apiKey: YOUR_FIREBASE_API_KEY
authDomain: clarity-c6def.firebaseapp.com
projectId: clarity-c6def
storageBucket: clarity-c6def.firebasestorage.app
messagingSenderId: 816058429370
appId: 1:816058429370:web:20c5dfc6d356a22d6e7783
measurementId: G-JHRLTJFE97
```

**These are OK to share** (they're meant for frontend use).

### Service Account Keys (Private - Keep Secret)
These must be added to `backend/.env`:
```
FIREBASE_PROJECT_ID=clarity-c6def
FIREBASE_PRIVATE_KEY=... (from service account JSON)
FIREBASE_CLIENT_EMAIL=... (from service account JSON)
```

**Never share these!**

---

## 🚀 Next Steps

### 1. Get Service Account Keys (For Backend)

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Select project: `clarity-c6def`
3. Navigate to: **Service Accounts**
4. Click: **Create Service Account**
5. Name: `clarity-backend`
6. Click: **Create and Continue**
7. Grant role: **Editor** (or use custom role with Firestore access)
8. Click: **Create Key**
9. Choose: **JSON**
10. Download the JSON file

### 2. Extract Keys from JSON

Open the downloaded JSON file and copy:
```json
{
  "project_id": "clarity-c6def",
  "private_key": "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n",
  "client_email": "clarity-backend@clarity-c6def.iam.gserviceaccount.com"
}
```

### 3. Update backend/.env

Edit `backend/.env` and replace:
```
FIREBASE_PROJECT_ID=clarity-c6def
FIREBASE_PRIVATE_KEY=-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n
FIREBASE_CLIENT_EMAIL=clarity-backend@clarity-c6def.iam.gserviceaccount.com
```

### 4. Set Up Firestore

1. Go to Firebase Console: https://console.firebase.google.com
2. Select: `clarity-c6def` project
3. Click: **Firestore Database**
4. Click: **Create Database**
5. Choose: **Start in production mode** (you can adjust rules later)
6. Region: **us-central1** (or closest to you)
7. Click: **Create**

### 5. Set Up Authentication

1. In Firebase Console, go to: **Authentication**
2. Click: **Get Started**
3. Enable: **Email/Password** (or Google, GitHub, etc.)
4. Click: **Save**

### 6. Set Up Cloud Storage

1. In Firebase Console, go to: **Storage**
2. Click: **Get Started**
3. Choose: **Start in production mode**
4. Region: **us-central1**
5. Click: **Done**

---

## 📋 Current Configuration Status

| Service | Status | Location |
|---------|--------|----------|
| Firebase Project | ✅ Created | `clarity-c6def` |
| Web Config | ✅ Configured | `backend/.env` + `frontend/lib/firebase.ts` |
| Service Account Keys | ⏳ Needed | Add to `backend/.env` |
| Firestore | ⏳ Set up | Create in Firebase Console |
| Authentication | ⏳ Set up | Enable in Firebase Console |
| Cloud Storage | ⏳ Set up | Create in Firebase Console |

---

## 💡 How to Use in Code

### Frontend (React)

```typescript
// import { auth, db, storage } from '@/lib/firebase';
import { auth, db, storage } from '@/lib/firebase';
import { signInWithEmail, createUserWithEmailAndPassword } from 'firebase/auth';
import { collection, getDocs } from 'firebase/firestore';

// Sign up
const signup = async (email, password) => {
  const userCredential = await createUserWithEmailAndPassword(auth, email, password);
  return userCredential.user;
};

// Get data from Firestore
const getQueries = async () => {
  const snapshot = await getDocs(collection(db, 'queries'));
  return snapshot.docs.map(doc => ({ id: doc.id, ...doc.data() }));
};
```

### Backend (Python)

```python
from firebase_admin import initialize_app, credentials, firestore
import os

# Initialize with service account
if not hasattr(initialize_app, '__dict__'):
    cred = credentials.Certificate({
        "type": "service_account",
        "project_id": os.getenv('FIREBASE_PROJECT_ID'),
        "private_key": os.getenv('FIREBASE_PRIVATE_KEY').replace('\\n', '\n'),
        "client_email": os.getenv('FIREBASE_CLIENT_EMAIL'),
    })
    app = initialize_app(cred)

# Get Firestore client
db = firestore.client()

# Write data
doc_ref = db.collection('queries').document('query_123')
doc_ref.set({
    'text': 'Why did market fall?',
    'response': '...',
    'timestamp': firestore.SERVER_TIMESTAMP
})

# Read data
doc = db.collection('queries').document('query_123').get()
print(doc.to_dict())
```

---

## 🆘 Troubleshooting

### Firebase Module Not Found
```bash
# Install Firebase packages
cd frontend
npm install firebase
```

### Service Account Key Issues
1. Download fresh JSON from Google Cloud Console
2. Copy `private_key` exactly (including newlines)
3. In `.env`, use format: `FIREBASE_PRIVATE_KEY=-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n`

### Firestore Permission Denied
1. Check service account has Firestore access
2. Check Firestore rules allow reads/writes
3. In Firebase Console → Firestore → Rules (set to allow for development)

---

## 📚 Resources

- [Firebase Documentation](https://firebase.google.com/docs)
- [Firebase Admin SDK (Python)](https://firebase.google.com/docs/database/admin/start)
- [Firebase Web SDK (JavaScript)](https://firebase.google.com/docs/web/setup)
- [Firestore Guide](https://firebase.google.com/docs/firestore)
- [Authentication](https://firebase.google.com/docs/auth)

---

## ✅ Summary

| Item | Status |
|------|--------|
| Web config added | ✅ Done |
| Backend `.env` updated | ✅ Done |
| Frontend Firebase module | ✅ Created |
| Service account setup | ⏳ TODO |
| Firestore setup | ⏳ TODO |
| Authentication setup | ⏳ TODO |

---

## 🚀 Ready to Continue

Once you:
1. Get service account keys
2. Update `backend/.env`
3. Set up Firestore, Auth, Storage in Firebase Console

Your Clarity app will have:
- ✅ User authentication
- ✅ Data persistence (Firestore)
- ✅ File storage (Cloud Storage)
- ✅ Full Firebase integration

**Next:** Run `./start.sh` and start developing!

---

**Clarity – Less noise. More understanding.**
