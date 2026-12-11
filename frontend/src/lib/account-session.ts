export type AccountProfile = Readonly<{
  fullName?: string;
  email?: string;
  programme?: string;
  entryCohort?: string;
}>;

export type AccountSession =
  | { status: "authenticated"; subject: string; profile: AccountProfile; signOut: () => Promise<void> }
  | { status: "signed-out" | "expired"; signIn?: () => Promise<void> }
  | { status: "loading" }
  | { status: "error"; retry?: () => Promise<void> };

export const signedOutSession: AccountSession = { status: "signed-out" };
