import { ReactNode } from "react";

export default function Auth({ children }: { children: ReactNode }) {
  return (
    <>
      <div className="account-bar" role="note">
        <span>Demo mode: there is no authentication. No login or password is required.</span>
        <a href="/">Choose another app</a>
      </div>
      {children}
    </>
  );
}
