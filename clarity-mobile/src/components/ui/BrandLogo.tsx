import * as React from "react";
import { Image, type ImageStyle, type StyleProp } from "react-native";

// TODO: replace icon.png with a square 1024×1024 export before App Store
// submission. The current asset is 1269×1240 (slightly off-square); EAS
// Build pads/scales for store submission, but a true square avoids any
// edge clipping on adaptive Android icons and visible squashing on iOS.
// Path resolves three levels up: src/components/ui → src/components →
// src → clarity-mobile (project root) → assets/images/icon.png.
const iconSource = require("../../../assets/images/icon.png");

type BrandLogoProps = {
  width?: number;
  height?: number;
  style?: StyleProp<ImageStyle>;
};

export function BrandLogo({ width = 48, height = 48, style }: BrandLogoProps) {
  return (
    <Image
      source={iconSource}
      style={[{ width, height }, style]}
      resizeMode="contain"
      accessibilityLabel="Clarity logo"
      accessibilityRole="image"
    />
  );
}
