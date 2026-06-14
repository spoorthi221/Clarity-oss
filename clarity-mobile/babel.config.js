module.exports = function (api) {
  api.cache(true);
  const isProduction = process.env.NODE_ENV === "production";
  return {
    presets: ["babel-preset-expo"],
    plugins: [
      // transform-remove-console must run BEFORE the worklets plugin —
      // worklets snapshot the function source and any console.* calls
      // that survive into the snapshot run on the UI thread, defeating
      // the strip. Keep it first so it's gone before workletization.
      ...(isProduction ? ["transform-remove-console"] : []),
      // react-native-worklets/plugin replaces the deprecated
      // "react-native-reanimated/plugin" entry-point in Reanimated 4
      // (the plugin moved to the react-native-worklets package). Must
      // be the LAST plugin per official docs — it transforms code that
      // earlier plugins have already produced.
      "react-native-worklets/plugin",
    ],
  };
};
