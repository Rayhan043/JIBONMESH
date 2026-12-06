"use client";

import { useEffect, useState } from "react";
import Dashboard from "@/components/Dashboard";
import Login from "@/components/Login";
import { getToken, setToken } from "@/lib/api";

export default function Home() {
  const [ready, setReady] = useState(false);
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    setSignedIn(!!getToken());
    setReady(true);
  }, []);

  if (!ready) return null;
  if (!signedIn) return <Login onSignedIn={() => setSignedIn(true)} />;
  return (
    <Dashboard
      onSignOut={() => {
        setToken(null);
        setSignedIn(false);
      }}
    />
  );
}
