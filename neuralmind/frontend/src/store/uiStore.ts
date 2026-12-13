import { create } from "zustand";

interface UiState {
  sidebarCollapsed: boolean;
  globalSearchQuery: string;
  toggleSidebar: () => void;
  setGlobalSearchQuery: (query: string) => void;
}

export const useUiStore = create<UiState>((set) => ({
  sidebarCollapsed: false,
  globalSearchQuery: "",
  toggleSidebar: () =>
    set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),
  setGlobalSearchQuery: (globalSearchQuery) => set({ globalSearchQuery }),
}));
