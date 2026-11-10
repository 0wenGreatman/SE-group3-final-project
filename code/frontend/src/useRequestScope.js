import { useEffect, useRef } from "react";

// Components are keyed by session identity in App. Never apply their old async
// completions after navigation or an account switch unmounts that identity.
export function useRequestScope() {
  const scope = useRef({ active: true, sequence: 0 });
  useEffect(() => {
    scope.current.active = true;
    return () => { scope.current.active = false; scope.current.sequence += 1; };
  }, []);
  return scope;
}
