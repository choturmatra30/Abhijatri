import React, { createContext, useContext, useEffect, useState } from 'react';
import { flushSync } from 'react-dom';
import { Theme } from '../types';
import { readStored, writeStored } from '../utils/safeStorage';

interface ThemeContextType {
  theme: Theme;
  setTheme: (theme: Theme) => void;
  toggleTheme: () => void;
}

const ThemeContext = createContext<ThemeContextType | undefined>(undefined);

const applyThemeClass = (theme: Theme) => {
  const root = document.documentElement;
  root.classList.toggle('dark', theme === 'dark');
  root.classList.toggle('light', theme === 'light');
};

/** Length of the circular reveal when the theme switch is pressed. */
const REVEAL_MS = 650;

export const ThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [theme, setThemeState] = useState<Theme>(() => {
    const saved = readStored('abhijatri_theme');
    return (saved === 'dark' || saved === 'light') ? saved : 'light';
  });

  useEffect(() => {
    writeStored('abhijatri_theme', theme);
    applyThemeClass(theme);
  }, [theme]);

  const setTheme = (newTheme: Theme) => {
    setThemeState(newTheme);
  };

  /**
   * The new theme grows over the old one as a circle from the top-right corner (owner, 30 Nov 2026),
   * using the browser's view transition: the old page is a still picture underneath, the new one is
   * revealed live. Browsers without view transitions, and reduced motion, switch at once.
   */
  const toggleTheme = () => {
    const next: Theme = theme === 'light' ? 'dark' : 'light';
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (typeof document.startViewTransition !== 'function' || reduced) {
      setThemeState(next);
      return;
    }
    // `theme-reveal` turns off the browser's cross-fade for this transition only (global.css).
    document.documentElement.classList.add('theme-reveal');
    const transition = document.startViewTransition(() => {
      flushSync(() => setThemeState(next));
      applyThemeClass(next);
    });
    void transition.finished.finally(() => document.documentElement.classList.remove('theme-reveal'));
    const corner = `${window.innerWidth}px 0px`;
    const radius = Math.hypot(window.innerWidth, window.innerHeight);
    transition.ready
      .then(() => {
        document.documentElement.animate(
          { clipPath: [`circle(0px at ${corner})`, `circle(${radius}px at ${corner})`] },
          { duration: REVEAL_MS, easing: 'cubic-bezier(0.4, 0, 0.2, 1)', pseudoElement: '::view-transition-new(root)' },
        );
      })
      .catch(() => {
        // The transition was skipped (for example the tab was hidden); the theme has still changed.
      });
  };

  return (
    <ThemeContext.Provider value={{ theme, setTheme, toggleTheme }}>
      {children}
    </ThemeContext.Provider>
  );
};

export const useTheme = () => {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error('useTheme must be used within a ThemeProvider');
  }
  return context;
};
