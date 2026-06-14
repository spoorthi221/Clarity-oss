import { useFonts } from "expo-font";

export function useAppFonts() {
  const [fontsLoaded] = useFonts({
    JetBrainsMono_400Regular: require("../../assets/fonts/JetBrainsMono_400Regular.ttf"),
    JetBrainsMono_500Medium: require("../../assets/fonts/JetBrainsMono_500Medium.ttf"),
    Manrope_400Regular: require("../../assets/fonts/Manrope_400Regular.ttf"),
    Manrope_500Medium: require("../../assets/fonts/Manrope_500Medium.ttf"),
    Manrope_600SemiBold: require("../../assets/fonts/Manrope_600SemiBold.ttf"),
    Manrope_700Bold: require("../../assets/fonts/Manrope_700Bold.ttf"),
    PlayfairDisplay_600SemiBold: require("../../assets/fonts/PlayfairDisplay_600SemiBold.ttf"),
    PlayfairDisplay_700Bold: require("../../assets/fonts/PlayfairDisplay_700Bold.ttf"),
  });

  return fontsLoaded;
}
