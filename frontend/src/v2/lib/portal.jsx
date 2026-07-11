import { createContext, useContext, useState } from "react";

const PortalContainerContext = createContext(null);

/** Portal target inside `.v2-theme` so modals inherit scoped CSS variables. */
export function PortalProvider({ children }) {
  const [container, setContainer] = useState(null);

  return (
    <PortalContainerContext.Provider value={container}>
      {children}
      <div ref={setContainer} id="v2-portal-root" />
    </PortalContainerContext.Provider>
  );
}

export function usePortalContainer() {
  return useContext(PortalContainerContext);
}
