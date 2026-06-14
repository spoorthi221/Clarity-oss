export type AuthMethod = "jwt" | "firebase";

export type AppUser = {
  id: string;
  name: string;
  email: string;
  phone: string;
  photoURL: string;
  investor_type: string;
  interests: string[];
  is_verified: boolean;
};

export type AuthResponse = {
  success: boolean;
  message: string;
  user?: AppUser;
  token?: string | null;
};

export type UserMe = {
  id: string;
  name: string | null;
  email: string | null;
  phone: string | null;
  investor_type: string | null;
  interests: string[] | null;
  is_verified: boolean;
  onboarding: Record<string, unknown> | null;
  onboardingCompleted: boolean;
};
