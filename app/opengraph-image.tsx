import { ImageResponse } from "next/og";

// The preview picture shown when a link to the site is shared.
export const alt = "Stillgreen: help keep your Slack status active on your schedule";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          padding: 96,
          background: "#0a0a0b",
          color: "#fafafa",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 32 }}>
          {/* The logo: a switch that is on. */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "flex-end",
              width: 176,
              height: 88,
              padding: 10,
              borderRadius: 44,
              background: "linear-gradient(45deg, #a3e635, #10b981)",
            }}
          >
            <div style={{ width: 68, height: 68, borderRadius: 34, background: "#ffffff" }} />
          </div>
          <div style={{ fontSize: 104, fontWeight: 700, letterSpacing: -3 }}>Stillgreen</div>
        </div>
        <div style={{ marginTop: 48, fontSize: 46, lineHeight: 1.3, color: "#d4d4d8" }}>
          Help keep your Slack status active on your schedule.
        </div>
        <div style={{ marginTop: 28, fontSize: 32, color: "#a1a1aa" }}>
          Free. Runs on your own computer. Your tokens never go to this website.
        </div>
      </div>
    ),
    size,
  );
}
