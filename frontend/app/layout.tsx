import type { ReactNode } from "react";
import "./styles.css";

export const metadata = {
  title: "VerityRAG | Verified document intelligence",
  description: "Ask your PDFs questions and inspect the evidence behind each verified answer.",
};

export default function Layout({ children }: { children: ReactNode }) {
  return <html lang="en" suppressHydrationWarning><body>{children}</body></html>;
}
