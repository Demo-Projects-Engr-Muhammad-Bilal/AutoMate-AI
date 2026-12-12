"use client";

import { useEffect, useState } from "react";

import { errorMessage } from "@/lib/admin-api";
import { listPublicVehicles, type PublicVehicle } from "@/lib/api";

/** Loads the public inventory once so the hero, the catalogue and the story photos share it. */
export function useShowroomCars() {
  const [cars, setCars] = useState<PublicVehicle[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tries, setTries] = useState(0);

  useEffect(() => {
    let alive = true;
    listPublicVehicles()
      .then((list) => alive && setCars(list))
      .catch((e) => alive && setError(errorMessage(e)));
    return () => {
      alive = false;
    };
  }, [tries]);

  return {
    cars,
    error,
    retry: () => {
      setError(null);
      setTries((n) => n + 1);
    },
  };
}
