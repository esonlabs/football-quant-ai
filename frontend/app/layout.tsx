import type { Metadata } from "next";
import { cookies } from "next/headers";
import { Inter, Noto_Sans_SC, Outfit } from "next/font/google";
import "./globals.css";
import { AppShell } from "@/components/AppShell";
import { AuthProvider } from "@/lib/auth-context";
import { DICTS, LanguageProvider } from "@/lib/i18n";
import type { Locale } from "@/lib/i18n";
import { SITE } from "@/lib/seo/site";
// Server-safe: import the static dict bag directly so generateMetadata
// (a server function) can read `DICTS[locale].meta` without reaching
// into the client-only LanguageProvider module.
import { DICTS as SERVER_DICTS } from "@/lib/i18n/server";

const fontSans = Inter({
  subsets: ["latin"],
  variable: "--font-sans",
});

const fontHeading = Outfit({
  subsets: ["latin"],
  variable: "--font-heading",
});

const fontZh = Noto_Sans_SC({
  subsets: ["latin"],
  weight: ["400", "500", "700"],
  variable: "--font-zh",
});

function detectInitialLocale(): Locale {
  try {
    const cookieLocale = cookies().get("fqa.locale")?.value;
    if (cookieLocale === "zh" || cookieLocale === "en") return cookieLocale;
  } catch {
    // cookies() can throw in some prerender contexts; ignore.
  }
  const envDefault = process.env.NEXT_PUBLIC_DEFAULT_LOCALE;
  if (envDefault === "zh" || envDefault === "en") return envDefault;
  return "en";
}

export function generateMetadata(): Metadata {
  const locale = detectInitialLocale();
  const meta = SERVER_DICTS[locale].meta;
  return {
    metadataBase: new URL(SITE.url),
    title: {
      default: meta.title,
      template: "%s | Football Quant AI",
    },
    description: meta.description,
    applicationName: SITE.name,
    keywords: meta.keywords,
    authors: [{ name: SITE.name }],
    openGraph: {
      type: "website",
      siteName: SITE.name,
      title: meta.ogTitle,
      description: meta.ogDescription,
      url: SITE.url,
      locale: locale === "zh" ? "zh_CN" : "en_US",
      images: [
        {
          url: "/og-default.svg",
          width: 1200,
          height: 630,
          alt: SITE.name,
        },
      ],
    },
    twitter: {
      card: "summary_large_image",
      title: meta.twitterTitle,
      description: meta.twitterDescription,
      images: ["/og-default.svg"],
    },
    alternates: {
      canonical: "/",
      languages: {
        en: "/",
        zh: "/?lang=zh",
        "x-default": "/",
      },
    },
    robots: SITE.indexable
      ? {
          index: true,
          follow: true,
          googleBot: {
            index: true,
            follow: true,
            "max-snippet": -1,
            "max-image-preview": "large",
          },
        }
      : { index: false, follow: false },
  };
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const initialLocale = detectInitialLocale();
  return (
    <html
      lang={initialLocale === "zh" ? "zh-CN" : "en"}
      className={`${fontSans.variable} ${fontHeading.variable} ${fontZh.variable}`}
      suppressHydrationWarning
    >
      <body className="font-sans antialiased text-ink-200 selection:bg-brand/40 selection:text-ink-950">
        <LanguageProvider initialLocale={initialLocale}>
          <AuthProvider>
            <AppShell>{children}</AppShell>
          </AuthProvider>
        </LanguageProvider>
      </body>
    </html>
  );
}
