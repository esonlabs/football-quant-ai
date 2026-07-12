import type { Config } from "tailwindcss";

/**
 * Design system — inspired by FIFA WC26 visual language:
 *   - Deep black canvas (ink) with high-saturation accent
 *   - Bold display numerals, geometric block style
 *   - Host-city theme palette (c26-*) for accents/illustrations
 *   - Indigo-rose sports semantics for home/draw/away
 */
const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        // Deep premium tech/sports analytics palette — True Black base for maximum contrast
        ink: {
          950: "#000000", // True Pitch Black background
          925: "#050508", // App canvas background
          900: "#08080C", // Page canvas background
          850: "#0F0F16", // Card background
          800: "#151522", // Inner card background
          750: "#1B1B2C", // Elevated surface background
          700: "#222235", // Border default
          600: "#2E2E48", // Border highlighted
          500: "#4E4E75", // De-emphasized text
          400: "#7A7AAB", // Muted text
          300: "#ADB5D1", // Standard copy text
          200: "#DFE3F0", // High contrast text
          100: "#F2F4F9", // White highlights
          50: "#FFFFFF",  // Pure white
        },
        // FIFA-26 inspired host-city saturated accents.
        // Use c26-XXX for thematic cards/badges/borders.
        c26: {
          // Mexico City — magenta/marigold
          mex:    { DEFAULT: "#E5095F", glow: "#FF4D8D" },
          // Atlanta — vivid red
          atl:    { DEFAULT: "#FF2E2E", glow: "#FF6868" },
          // Dallas — lime/electric green
          dal:    { DEFAULT: "#7BFF1F", glow: "#B4FF66" },
          // Houston — warm orange
          hou:    { DEFAULT: "#FF7A1A", glow: "#FFB066" },
          // Los Angeles — sun gold
          lax:    { DEFAULT: "#FFC400", glow: "#FFDD66" },
          // Miami — turquoise
          mia:    { DEFAULT: "#15D6C8", glow: "#5AEDDF" },
          // Monterrey — deep blue
          mty:    { DEFAULT: "#1A5BFF", glow: "#5C8CFF" },
          // Guadalajara — rose pink
          gdl:    { DEFAULT: "#FF3D9A", glow: "#FF7DBA" },
          // Toronto — maple red
          tor:    { DEFAULT: "#D62828", glow: "#FF5C5C" },
          // Vancouver — glacier cyan
          van:    { DEFAULT: "#3DCCFF", glow: "#80E0FF" },
          // Philadelphia — royal blue
          phi:    { DEFAULT: "#1E40FF", glow: "#6678FF" },
          // Seattle — neon teal
          sea:    { DEFAULT: "#00E5C4", glow: "#5CFFE0" },
          // San Francisco — violet
          sfo:    { DEFAULT: "#7A2EFF", glow: "#A974FF" },
          // Kansas City — sky blue
          kc:     { DEFAULT: "#2E9BFF", glow: "#7ABDFF" },
          // Boston — patriot red
          bos:    { DEFAULT: "#E8003C", glow: "#FF4D78" },
          // New York — deep marigold
          nyc:    { DEFAULT: "#FF9500", glow: "#FFB84D" },
        },
        // Sport semantic accents (home/draw/away) — punchier
        accent: {
          home:     "#3D6BFF", // Home win — electric royal
          homeGlow: "#7E9CFF",
          draw:     "#FFB400", // Draw — sun gold
          drawGlow: "#FFD05C",
          away:     "#FF1F4D", // Away win — saturated red
          awayGlow: "#FF6680",
        },
        good: "#00D68F",  // High confidence — bright emerald
        warn: "#FFB400",  // Medium confidence — amber/gold
        bad: "#FF1F4D",   // Low confidence — alarm red
        // Brand signal
        brand: {
          DEFAULT: "#FFC400", // Sun gold (LA host-city)
          ink: "#03050A",
        },
      },
      fontFamily: {
        sans: ["var(--font-sans)", "sans-serif"],
        heading: ["var(--font-heading)", "sans-serif"],
        zh: ["var(--font-zh)", "sans-serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"],
      },
      boxShadow: {
        card:    "0 1px 0 rgba(255, 255, 255, 0.06) inset, 0 4px 30px rgba(0, 0, 0, 0.45)",
        glass:   "0 8px 32px 0 rgba(0, 0, 0, 0.5)",
        "card-strong": "0 2px 0 rgba(255, 255, 255, 0.08) inset, 0 12px 40px rgba(0, 0, 0, 0.55)",
        "glow-home":  "0 0 18px rgba(61, 107, 255, 0.45)",
        "glow-draw":  "0 0 18px rgba(255, 180, 0, 0.4)",
        "glow-away":  "0 0 18px rgba(255, 31, 77, 0.45)",
        "glow-good":  "0 0 18px rgba(0, 214, 143, 0.35)",
        "glow-warn":  "0 0 18px rgba(255, 180, 0, 0.35)",
        "glow-bad":   "0 0 18px rgba(255, 31, 77, 0.4)",
        "glow-lax":   "0 0 22px rgba(255, 196, 0, 0.45)",
        "glow-mia":   "0 0 22px rgba(21, 214, 200, 0.45)",
        "glow-mex":   "0 0 22px rgba(229, 9, 95, 0.45)",
        "glow-dal":   "0 0 22px rgba(123, 255, 31, 0.4)",
        "glow-sea":   "0 0 22px rgba(0, 229, 196, 0.4)",
        "glow-tor":   "0 0 22px rgba(214, 40, 40, 0.4)",
      },
      animation: {
        "pulse-subtle": "pulse-subtle 4s cubic-bezier(0.4, 0, 0.6, 1) infinite",
        "fade-in-up":   "fade-in-up 0.5s ease-out forwards",
        "marquee":      "marquee 38s linear infinite",
        "shine":        "shine 3s linear infinite",
        "breathe":      "breathe 6s ease-in-out infinite",
      },
      keyframes: {
        "pulse-subtle": {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.65" },
        },
        "fade-in-up": {
          "0%": { opacity: "0", transform: "translateY(10px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        "marquee": {
          "0%":   { transform: "translateX(0%)" },
          "100%": { transform: "translateX(-50%)" },
        },
        "shine": {
          "0%":   { backgroundPosition: "200% 0" },
          "100%": { backgroundPosition: "-200% 0" },
        },
        "breathe": {
          "0%, 100%": { transform: "scale(1)", opacity: "0.85" },
          "50%":      { transform: "scale(1.04)", opacity: "1" },
        },
      },
      backgroundImage: {
        // Bold geometric "26-style" diagonal stripe pattern
        "diag-stripes":
          "repeating-linear-gradient(135deg, rgba(255,255,255,0.03) 0 12px, transparent 12px 24px)",
        "brand-gradient":
          "linear-gradient(135deg, #FFC400 0%, #FF7A1A 45%, #FF1F4D 100%)",
        "city-gradient":
          "linear-gradient(135deg, #15D6C8 0%, #1A5BFF 50%, #7A2EFF 100%)",
        "stadium-radial":
          "radial-gradient(circle at 50% 0%, rgba(255,196,0,0.18), transparent 55%), radial-gradient(circle at 0% 100%, rgba(21,214,200,0.12), transparent 50%), radial-gradient(circle at 100% 80%, rgba(229,9,95,0.10), transparent 50%)",
      },
      opacity: {
        // Non-default opacity stops (Tailwind ships 0,5,10,20...100 only)
        3:  "0.03",
        6:  "0.06",
        8:  "0.08",
        12: "0.12",
        15: "0.15",
        18: "0.18",
        22: "0.22",
        25: "0.25",
        35: "0.35",
        45: "0.45",
        55: "0.55",
        65: "0.65",
        85: "0.85",
      },
      borderOpacity: {
        3:  "0.03",
        6:  "0.06",
        8:  "0.08",
        12: "0.12",
        15: "0.15",
        22: "0.22",
      },
    },
  },
  plugins: [],
};

export default config;
