import type { CapacitorConfig } from "@capacitor/cli";

const config: CapacitorConfig = {
  appId: "ai.nick.hunter",
  appName: "HUNTER AI",
  webDir: "dist",
  android: {
    allowMixedContent: false
  }
};

export default config;
