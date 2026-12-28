import "@fontsource-variable/inter";
import "./globals.css";
export const metadata = {
  title: "Signal · Brand visibility",
  description:
    "Inspect web readiness, crawler permissions and AI recommendations.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
