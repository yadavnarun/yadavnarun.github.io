export type ColorMode = "light" | "dark";

export interface Theme {
  id: string;
  name: string;
  className: string;
  baseVariables: Record<string, string>;
  light: Record<string, string>;
  dark: Record<string, string>;
}

// Neo-Brutalist Theme
export const themes: Theme[] = [
  {
    id: "brutalist",
    name: "Brutalist",
    className: "theme-brutalist",
    baseVariables: {
      "--font-display": "var(--ff-display), sans-serif",
      "--font-body": "var(--ff-mono), monospace",
      "--font-mono": "var(--ff-mono), monospace",
      "--letter-spacing": "0em",
      "--line-height": "1.6",
      "--border-width": "2px",
      "--shadow-offset": "4px",
      "--radius": "0px",
      "--transition-speed": "0.15s",
    },
    light: {
      "--bg": "#ffffff",
      "--bg-alt": "#f0f0e8",
      "--text": "#0a0a0a",
      "--text-muted": "#444444",
      "--accent": "#00cc6a",
      "--accent-text": "#007a3e",
      "--accent-2": "#e62650",
      "--accent-3": "#a67c00",
      "--accent-4": "#0099cc",
      "--border": "#0a0a0a",
      "--shadow": "#0a0a0a",
      "--glow-color": "rgba(0, 200, 100, 0.12)",
    },
    dark: {
      "--bg": "#050505",
      "--bg-alt": "#111111",
      "--text": "#ffffff",
      "--text-muted": "#999999",
      "--accent": "#00ff88",
      "--accent-text": "#00ff88",
      "--accent-2": "#ff3366",
      "--accent-3": "#ffcc00",
      "--accent-4": "#00ccff",
      "--border": "#ffffff",
      "--shadow": "#ffffff",
      "--glow-color": "rgba(0, 255, 136, 0.1)",
    },
  },
];

export const getRandomTheme = (): Theme => {
  return themes[0];
};

export const applyTheme = (theme: Theme, mode: ColorMode = "dark") => {
  const root = document.documentElement;

  Object.entries(theme.baseVariables).forEach(([key, value]) => {
    root.style.setProperty(key, value);
  });

  const colorVariables = mode === "dark" ? theme.dark : theme.light;
  Object.entries(colorVariables).forEach(([key, value]) => {
    root.style.setProperty(key, value);
  });

  document.body.className = `${theme.className} mode-${mode}`;
};
