import { initializeApp, type FirebaseApp } from "firebase/app";
import { getStorage, type FirebaseStorage } from "firebase/storage";
import {
    getAuth,
    GoogleAuthProvider,
    OAuthProvider,
    signInWithPopup,
    RecaptchaVerifier,
    signInWithPhoneNumber,
    PhoneAuthProvider,
    onAuthStateChanged,
    type Auth,
    type ConfirmationResult,
    type Unsubscribe,
} from "firebase/auth";

const firebaseConfig = {
    apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
    authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
    projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
    storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET,
    messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID,
    appId: import.meta.env.VITE_FIREBASE_APP_ID,
    measurementId: import.meta.env.VITE_FIREBASE_MEASUREMENT_ID,
};

const isConfigured = Boolean(firebaseConfig.apiKey && firebaseConfig.projectId);

let _app: FirebaseApp | null = null;
let _auth: Auth | null = null;

function getApp(): FirebaseApp {
    if (!_app) {
        _app = initializeApp(firebaseConfig);
    }
    return _app;
}

// Storage — exported for backward compatibility with vault upload code.
// Fails gracefully to null if Firebase is not configured.
export let storage: FirebaseStorage | null = null;
if (isConfigured) {
    try {
        storage = getStorage(getApp());
    } catch (e) {
        console.warn("Firebase Storage not available:", e);
    }
}

const googleProvider = new GoogleAuthProvider();
const appleProvider = new OAuthProvider("apple.com");
appleProvider.addScope("email");
appleProvider.addScope("name");

/**
 * Sign in with Google popup. Returns the Firebase ID token
 * which can be sent to the backend for verification.
 */
export function getFirebaseAuth(): Auth {
    if (!isConfigured) {
        throw new Error("Firebase is not configured. Set VITE_FIREBASE_API_KEY and VITE_FIREBASE_PROJECT_ID.");
    }
    if (!_auth) {
        _auth = getAuth(getApp());
    }
    return _auth;
}

export async function signInWithGoogle(): Promise<{ idToken: string; email: string; name: string }> {
    const auth = getFirebaseAuth();
    const result = await signInWithPopup(auth, googleProvider);
    const idToken = await result.user.getIdToken();
    return {
        idToken,
        email: result.user.email || "",
        name: result.user.displayName || "",
    };
}

export async function signInWithApple(): Promise<{ idToken: string; email: string; name: string }> {
    const auth = getFirebaseAuth();
    const result = await signInWithPopup(auth, appleProvider);
    const idToken = await result.user.getIdToken();
    return {
        idToken,
        email: result.user.email || "",
        name: result.user.displayName || "",
    };
}

// ─── Firebase Phone Auth (OTP via SMS) ─────────────────────────────

let _recaptchaVerifier: RecaptchaVerifier | null = null;
let _confirmationResult: ConfirmationResult | null = null;

/**
 * Set up invisible reCAPTCHA on a button element.
 * Call this once when the Register page mounts.
 *
 * @param buttonId  The DOM id of the "Send OTP" button (e.g. "send-otp-btn")
 */
export function setupRecaptcha(buttonId: string): void {
    const auth = getFirebaseAuth();

    // Clear previous verifier if any
    if (_recaptchaVerifier) {
        _recaptchaVerifier.clear();
        _recaptchaVerifier = null;
    }

    _recaptchaVerifier = new RecaptchaVerifier(auth, buttonId, {
        size: "invisible",
        callback: () => {
            // reCAPTCHA solved — allow sendPhoneOTP to proceed
        },
    });
}

/**
 * Send OTP to a phone number via Firebase.
 *
 * @param phoneNumber  Full E.164 format, e.g. "+918861565595"
 * @returns true if OTP was sent
 */
export async function sendPhoneOTP(phoneNumber: string): Promise<boolean> {
    const auth = getFirebaseAuth();

    if (!_recaptchaVerifier) {
        throw new Error("Call setupRecaptcha() first");
    }

    _confirmationResult = await signInWithPhoneNumber(auth, phoneNumber, _recaptchaVerifier);
    return true;
}

/**
 * Verify the 6-digit OTP code the user received.
 *
 * @returns Firebase ID token (to send to your backend for registration)
 */
export async function verifyPhoneOTP(otpCode: string): Promise<{ idToken: string; phone: string }> {
    if (!_confirmationResult) {
        throw new Error("No OTP was sent. Call sendPhoneOTP() first.");
    }

    const credential = PhoneAuthProvider.credential(
        _confirmationResult.verificationId,
        otpCode,
    );

    // Verify with Firebase — this also signs in the user temporarily
    const auth = getFirebaseAuth();
    const { user } = await auth.signInWithCredential(credential) as any;

    // We don't want a persistent Firebase session for phone-only registration,
    // so we'll get the token and let the backend handle actual user creation.
    const idToken = await user.getIdToken();

    // Sign out the temporary Firebase phone-auth session
    // (backend creates the real user record)
    await auth.signOut();

    return {
        idToken,
        phone: user.phoneNumber || "",
    };
}

/**
 * Wait for Firebase Auth to finish rehydrating its persisted auth state.
 * On page load / navigation, `auth.currentUser` is null until Firebase
 * calls `onAuthStateChanged` for the first time. This helper resolves
 * once that initial callback fires (or after a short timeout).
 */
let _authReady: Promise<void> | null = null;
export function waitForFirebaseAuth(): Promise<void> {
    if (!isConfigured) return Promise.resolve();
    if (_authReady) return _authReady;
    _authReady = new Promise<void>((resolve) => {
        const auth = getFirebaseAuth();
        // If currentUser is already set, Firebase has rehydrated
        if (auth.currentUser) { resolve(); return; }
        const timeout = setTimeout(resolve, 3000); // 3s max wait
        const unsub = onAuthStateChanged(auth, () => {
            clearTimeout(timeout);
            unsub();
            resolve();
        });
    });
    return _authReady;
}

/**
 * Try to get a fresh Firebase ID token from the currently signed-in Firebase user.
 * Returns null if no Firebase user is signed in (e.g. email/password login without Firebase).
 */
export async function refreshFirebaseToken(): Promise<string | null> {
    if (!isConfigured) return null;
    try {
        const auth = getFirebaseAuth();
        const user = auth.currentUser;
        if (!user) return null;
        return await user.getIdToken(true);
    } catch {
        return null;
    }
}

/**
 * Set up a Firebase auth state listener that keeps the stored token fresh.
 * Call once on app mount. Returns an unsubscribe function.
 */
export function setupAuthTokenRefresh(onTokenRefresh: (token: string) => void): Unsubscribe {
    if (!isConfigured) return () => {};
    const auth = getFirebaseAuth();
    return onAuthStateChanged(auth, async (user) => {
        if (user) {
            try {
                const token = await user.getIdToken();
                onTokenRefresh(token);
            } catch {
                // Token refresh failed — will be caught on next API call
            }
        }
    });
}
