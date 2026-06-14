import { getApp, getApps, initializeApp } from "firebase/app";
import firebase from "firebase/compat/app";
import "firebase/compat/auth";
import {
  GoogleAuthProvider,
  OAuthProvider,
  PhoneAuthProvider,
  getAuth,
  initializeAuth,
  signInWithCredential,
  signInWithPopup,
  type Auth,
} from "firebase/auth";
// AsyncStorage is required by Firebase Auth's React Native persistence layer
// (getReactNativePersistence). Without it, auth.currentUser is null after a
// cold restart, breaking ID-token refresh and signing the user out on the
// next 401. AsyncStorage is already a transitive dep of firebase/auth.
import AsyncStorage from "@react-native-async-storage/async-storage";
// getReactNativePersistence ships in firebase/auth's RN bundle (resolved by
// Metro's `react-native` field) but is omitted from the default TS typings,
// so a ts-expect-error is required on the import.
// @ts-expect-error — exported at runtime from firebase/auth's RN entry.
import { getReactNativePersistence } from "firebase/auth";
import { Platform } from "react-native";

const firebaseConfig = {
  apiKey: process.env.EXPO_PUBLIC_FIREBASE_API_KEY,
  authDomain: process.env.EXPO_PUBLIC_FIREBASE_AUTH_DOMAIN,
  projectId: process.env.EXPO_PUBLIC_FIREBASE_PROJECT_ID,
  storageBucket: process.env.EXPO_PUBLIC_FIREBASE_STORAGE_BUCKET,
  messagingSenderId: process.env.EXPO_PUBLIC_FIREBASE_MESSAGING_SENDER_ID,
  appId: process.env.EXPO_PUBLIC_FIREBASE_APP_ID,
  measurementId: process.env.EXPO_PUBLIC_FIREBASE_MEASUREMENT_ID,
};

let authPromise: Promise<Auth> | null = null;


// Immediately initialize Firebase at the module level to ensure
// the [DEFAULT] app exists before anything (like Recaptcha) can use it.
const isFirebaseConfigured = Boolean(firebaseConfig.apiKey && firebaseConfig.projectId);
if (isFirebaseConfigured) {
  // Modular initialization
  if (getApps().length === 0) {
    initializeApp(firebaseConfig);
  }
  // Compat initialization (required for expo-firebase-recaptcha)
  if (!firebase.apps.length) {
    firebase.initializeApp(firebaseConfig);
  }
}

function ensureFirebaseConfigured() {
  if (!firebaseConfig.apiKey || !firebaseConfig.projectId) {
    throw new Error(
      "Firebase is not configured. Set EXPO_PUBLIC_FIREBASE_API_KEY and EXPO_PUBLIC_FIREBASE_PROJECT_ID.",
    );
  }
}

function createNonce(length = 32): string {
  const chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";
  let nonce = "";
  for (let index = 0; index < length; index += 1) {
    nonce += chars.charAt(Math.floor(Math.random() * chars.length));
  }
  return nonce;
}

async function getFirebaseAuth(): Promise<Auth> {
  if (authPromise) return authPromise;

  authPromise = (async () => {
    ensureFirebaseConfigured();
    const app = getApp(); // Use default app initialized at top level

    // On web, fall back to getAuth — getReactNativePersistence is RN-only and
    // signInWithPopup expects the default browser persistence.
    if (Platform.OS === "web") {
      return getAuth(app);
    }

    // On native, wire up AsyncStorage-backed persistence so auth state
    // survives cold restarts. initializeAuth throws if Auth is already
    // initialized for this app (e.g. after a Fast Refresh or because compat
    // bootstrapped it); fall back to getAuth in that case.
    try {
      return initializeAuth(app, {
        persistence: getReactNativePersistence(AsyncStorage),
      });
    } catch {
      return getAuth(app);
    }
  })();

  return authPromise;
}

export async function signInWithGoogleIdToken(googleIdToken: string): Promise<{
  idToken: string;
  email: string;
  name: string;
}> {
  if (!googleIdToken) {
    throw new Error("Google sign-in did not return an ID token.");
  }

  const auth = await getFirebaseAuth();
  const credential = GoogleAuthProvider.credential(googleIdToken);
  const result = await signInWithCredential(auth, credential);
  const idToken = await result.user.getIdToken();

  return {
    idToken,
    email: result.user.email || "",
    name: result.user.displayName || "",
  };
}

export async function signInWithApple(): Promise<{
  idToken: string;
  email: string;
  name: string;
}> {
  const auth = await getFirebaseAuth();

  if (Platform.OS === "web") {
    const provider = new OAuthProvider("apple.com");
    provider.addScope("email");
    provider.addScope("name");
    const result = await signInWithPopup(auth, provider);
    const idToken = await result.user.getIdToken();
    return {
      idToken,
      email: result.user.email || "",
      name: result.user.displayName || "",
    };
  }

  if (Platform.OS !== "ios") {
    throw new Error("Apple Sign In is only available on iOS.");
  }

  const AppleAuthentication = await import("expo-apple-authentication");
  const Crypto = await import("expo-crypto");

  const rawNonce = createNonce();
  const nonce = await Crypto.digestStringAsync(Crypto.CryptoDigestAlgorithm.SHA256, rawNonce);
  const appleCredential = await AppleAuthentication.signInAsync({
    requestedScopes: [
      AppleAuthentication.AppleAuthenticationScope.FULL_NAME,
      AppleAuthentication.AppleAuthenticationScope.EMAIL,
    ],
    nonce,
  });

  if (!appleCredential.identityToken) {
    throw new Error("Apple sign-in did not return an identity token.");
  }

  const provider = new OAuthProvider("apple.com");
  const credential = provider.credential({
    idToken: appleCredential.identityToken,
    rawNonce,
  });
  const result = await signInWithCredential(auth, credential);
  const idToken = await result.user.getIdToken();

  return {
    idToken,
    email: result.user.email || "",
    name: result.user.displayName || "",
  };
}

export async function refreshFirebaseIdToken(): Promise<string | null> {
  try {
    const auth = await getFirebaseAuth();
    const user = auth.currentUser;
    if (!user) return null;
    return await user.getIdToken(true);
  } catch {
    return null;
  }
}

export async function sendPhoneOTP(
  phoneNumber: string,
  recaptchaVerifier: any
): Promise<string> {
  const auth = await getFirebaseAuth();
  const phoneProvider = new PhoneAuthProvider(auth);
  const verificationId = await phoneProvider.verifyPhoneNumber(
    phoneNumber,
    recaptchaVerifier
  );
  return verificationId;
}

export async function verifyPhoneOTP(
  verificationId: string,
  code: string
): Promise<{ idToken: string }> {
  const auth = await getFirebaseAuth();
  const credential = PhoneAuthProvider.credential(verificationId, code);
  const result = await signInWithCredential(auth, credential);
  const idToken = await result.user.getIdToken();
  return { idToken };
}

export async function signOutFirebase(): Promise<void> {
  try {
    const auth = await getFirebaseAuth();
    await auth.signOut();
  } catch {
    // Ignore Firebase sign-out failures so local session cleanup always continues.
  }
}
