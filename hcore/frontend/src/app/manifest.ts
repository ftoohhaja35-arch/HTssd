import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "H-CORE by HTS",
    short_name: "H-CORE",
    description: "H-CORE by HTS – Humanitarian Tech Solutions",
    start_url: "/ar",
    display: "standalone",
    dir: "rtl",
    lang: "ar",
    background_color: "#F8FAFC",
    theme_color: "#0B1F3A",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
    ],
  };
}
