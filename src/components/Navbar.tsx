import { useState, useEffect, useRef } from "react";
import Link from "next/link";
import { HiMenuAlt3, HiX, HiSun, HiMoon } from "react-icons/hi";
import { themes, ColorMode, applyTheme } from "../lib/themes";
import { meetUrl, bookCall, preloadBooking, RESUME_URL } from "../lib/track";

const MODE_STORAGE_KEY = "narun-mode";

const navLinks = [
  { name: "Services", href: "/services" },
  { name: "Work", href: "/work" },
  { name: "Notes", href: "/notes" },
  { name: "About", href: "/about" },
  { name: "FAQ", href: "/#faq" },
  { name: "Resume", href: RESUME_URL, external: true },
];

// Pages use client-side navigation. The FAQ hash and external links stay plain
// anchors: _app.tsx smooth-scrolls hash links on the home page.
const NavLink = ({ link, ...rest }: {
  link: (typeof navLinks)[number];
  className: string;
  onClick?: () => void;
}) =>
  link.external || link.href.includes("#") ? (
    <a href={link.href} {...rest} {...(link.external && { target: "_blank", rel: "noopener noreferrer" })}>
      {link.name}
    </a>
  ) : (
    <Link href={link.href} {...rest}>{link.name}</Link>
  );

const Navbar = () => {
  const [isScrolled, setIsScrolled] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [colorMode, setColorMode] = useState<ColorMode>("dark");
  const [mounted, setMounted] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const handleScroll = () => {
      setIsScrolled(window.scrollY > 50);
    };

    window.addEventListener("scroll", handleScroll);
    return () => window.removeEventListener("scroll", handleScroll);
  }, []);

  useEffect(() => {
    const savedMode = localStorage.getItem(MODE_STORAGE_KEY) as ColorMode | null;
    const systemPrefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    const mode = savedMode || (systemPrefersDark ? "dark" : "light");
    // Browser-only preference: set after hydration so the first render matches the server.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setColorMode(mode);
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!isMobileMenuOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setIsMobileMenuOpen(false);
      menuButton.current?.focus();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isMobileMenuOpen]);

  const toggleMode = () => {
    const newMode = colorMode === "dark" ? "light" : "dark";
    setColorMode(newMode);
    applyTheme(themes[0], newMode);
    localStorage.setItem(MODE_STORAGE_KEY, newMode);
  };

  return (
    <>
      <nav className={`navbar ${isScrolled ? "navbar--visible" : ""}`}>
        <div className="navbar__inner">
          <Link href="/" className="navbar__logo">
            NARUN<span>.</span>
          </Link>

          {/* Desktop Links + Theme Toggle */}
          <div className="navbar__links">
            {navLinks.map((link) => (
              <NavLink key={link.name} link={link} className="navbar__link" />
            ))}
            {/* Theme Toggle - part of nav */}
            {mounted && (
              <button
                className="navbar__theme-toggle"
                onClick={toggleMode}
                aria-label={`Switch to ${colorMode === "dark" ? "light" : "dark"} mode`}
              >
                {colorMode === "dark" ? <HiSun /> : <HiMoon />}
              </button>
            )}
          </div>

          {/* Right side */}
          <div className="navbar__actions">
            <a
              href={meetUrl("nav")}
              target="_blank"
              rel="noopener noreferrer"
              className="navbar__cta"
              onClick={(e) => bookCall(e, "nav")}
                onMouseEnter={preloadBooking}
            >
              Book a call
            </a>

            {/* Mobile Theme Toggle */}
            {mounted && (
              <button
                className="navbar__theme-toggle navbar__theme-toggle--mobile"
                onClick={toggleMode}
                aria-label={`Switch to ${colorMode === "dark" ? "light" : "dark"} mode`}
              >
                {colorMode === "dark" ? <HiSun /> : <HiMoon />}
              </button>
            )}

            {/* Mobile Menu Button */}
            <button
              ref={menuButton}
              className="navbar__mobile-toggle"
              aria-expanded={isMobileMenuOpen}
              aria-controls="mobile-menu"
              onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
              aria-label="Toggle menu"
            >
              {isMobileMenuOpen ? <HiX /> : <HiMenuAlt3 />}
            </button>
          </div>
        </div>
      </nav>

      {/* Mobile Menu */}
      {isMobileMenuOpen && (
        <div id="mobile-menu" className="mobile-menu mobile-menu--open">
          <div className="mobile-menu__content">
            {navLinks.map((link) => (
              <NavLink
                key={link.name}
                link={link}
                className="mobile-menu__link"
                onClick={() => setIsMobileMenuOpen(false)}
              />
            ))}
            <a
              href={meetUrl("mobile-menu")}
              target="_blank"
              rel="noopener noreferrer"
              className="mobile-menu__cta"
              onClick={(e) => {
                bookCall(e, "mobile-menu");
                setIsMobileMenuOpen(false);
              }}
            >
              Book a call
            </a>
          </div>
        </div>
      )}
    </>
  );
};

export default Navbar;
