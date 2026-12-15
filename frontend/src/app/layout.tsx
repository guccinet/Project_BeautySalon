import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "beautysalon. — ระบบจองคิว & สะสมแต้มร้านเสริมสวย",
  description: "จองคิวทำผม สะสมแต้ม และจัดการคิวร้านเสริมสวยผ่าน LINE OA และ Web Dashboard",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="th">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
