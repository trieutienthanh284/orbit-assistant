import { useEffect, useState } from "react";

/** Ngưỡng bố cục (spec 5.1 v0.3). */
export const RAIL_BELOW = 960; // < 960px: sidebar thu thành dải icon
export const PANEL_INLINE_FROM = 1240; // ≥ 1240px: panel phải là cột cố định; hẹp hơn: ngăn trượt

export function useWindowWidth() {
  const [w, setW] = useState(() => window.innerWidth);
  useEffect(() => {
    const on = () => setW(window.innerWidth);
    window.addEventListener("resize", on);
    return () => window.removeEventListener("resize", on);
  }, []);
  return w;
}

export function useHash() {
  const [hash, setHash] = useState(() => window.location.hash);
  useEffect(() => {
    const on = () => setHash(window.location.hash);
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return hash;
}

export function useLayout() {
  const width = useWindowWidth();
  return { width, rail: width < RAIL_BELOW, panelInline: width >= PANEL_INLINE_FROM };
}
