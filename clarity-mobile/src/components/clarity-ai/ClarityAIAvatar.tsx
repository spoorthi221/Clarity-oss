import React, { useEffect } from 'react';
import { View, StyleSheet } from 'react-native';
import Animated, {
  useSharedValue,
  useAnimatedStyle,
  useAnimatedProps,
  withTiming,
  withRepeat,
  withSequence,
  withDelay,
  Easing,
  interpolate,
  Extrapolation,
  type SharedValue,
} from 'react-native-reanimated';
import Svg, { Circle, Ellipse, Path, Defs, RadialGradient, Stop, LinearGradient } from 'react-native-svg';
import { colors } from '@/src/theme/tokens';

export type ClarityAIState = 'idle' | 'listening' | 'thinking' | 'speaking' | 'alert' | 'success';
export type ClarityAISize = 'xs' | 'sm' | 'md' | 'lg';

interface ClarityAIAvatarProps {
  size?: ClarityAISize;
  state?: ClarityAIState;
  style?: any;
}

const SIZE_MAP: Record<ClarityAISize, { container: number; face: number; dot: number; ring: number }> = {
  xs: { container: 24, face: 14, dot: 2, ring: 28 },
  sm: { container: 32, face: 18, dot: 2.5, ring: 38 },
  md: { container: 48, face: 26, dot: 3, ring: 56 },
  lg: { container: 64, face: 36, dot: 4, ring: 76 },
};

const AnimatedPath = Animated.createAnimatedComponent(Path);
const AnimatedEllipse = Animated.createAnimatedComponent(Ellipse);
const AnimatedCircle = Animated.createAnimatedComponent(Circle);
const AnimatedSvg = Animated.createAnimatedComponent(Svg);

// ── Animated child components ───────────────────────────────────────────
//   Each is rendered inside an Array.map in the parent. The animated
//   styles MUST live in their own component so `useAnimatedStyle` is a
//   top-level hook in a stable component scope (lint rule
//   react-hooks/rules-of-hooks). Behavior preserved 1:1 from the
//   previous inline implementation.

function OrbitDot({
  index,
  time,
  containerSize,
  dotSize,
}: {
  index: number;
  time: SharedValue<number>;
  containerSize: number;
  dotSize: number;
}) {
  const orbitStyle = useAnimatedStyle(() => {
    const delayOffset = index * 0.33;
    const t = (time.value + delayOffset) % 1;
    const opacity = interpolate(t, [0, 0.5, 1], [0.4, 1, 0.4]);
    const scale = interpolate(t, [0, 0.5, 1], [0.8, 1, 0.8]);
    const rotate = t * 360;
    return {
      opacity,
      transform: [
        { rotate: `${rotate}deg` },
        { translateY: -(containerSize / 2 + dotSize * 2) },
        { scale },
      ],
    };
  });

  return (
    <Animated.View
      style={[
        styles.orbitDot,
        { width: dotSize, height: dotSize },
        orbitStyle,
      ]}
    />
  );
}

function Ripple({
  index,
  time,
  containerSize,
}: {
  index: number;
  time: SharedValue<number>;
  containerSize: number;
}) {
  const rippleStyle = useAnimatedStyle(() => {
    const delayOffset = index * 0.46; // approx 1.5s duration, delay 0.7s
    const t = (time.value + delayOffset) % 1;
    const scale = interpolate(t, [0, 1], [1, 1.6]);
    const opacity = interpolate(t, [0, 1], [0.5, 0]);
    return {
      opacity,
      transform: [{ scale }],
    };
  });

  return (
    <Animated.View
      style={[
        styles.ripple,
        { width: containerSize, height: containerSize },
        rippleStyle,
      ]}
    />
  );
}

function Sparkle({
  index,
  time,
  containerSize,
  dotSize,
}: {
  index: number;
  time: SharedValue<number>;
  containerSize: number;
  dotSize: number;
}) {
  const sparkleStyle = useAnimatedStyle(() => {
    const t = Math.max(0, time.value - index * 0.05); // simplified delay
    const radius = containerSize * 0.8;
    const angle = index * 60 * (Math.PI / 180);
    const x = interpolate(t, [0, 1], [0, Math.cos(angle) * radius]);
    const y = interpolate(t, [0, 1], [0, Math.sin(angle) * radius]);
    const opacity = interpolate(t, [0, 1], [1, 0]);
    const scale = interpolate(t, [0, 1], [1, 0]);

    return {
      opacity,
      transform: [{ translateX: x }, { translateY: y }, { scale }],
    };
  });

  return (
    <Animated.View
      style={[
        styles.sparkle,
        { width: dotSize, height: dotSize },
        sparkleStyle,
      ]}
    />
  );
}

export function ClarityAIAvatar({ size = 'md', state = 'idle', style }: ClarityAIAvatarProps) {
  const s = SIZE_MAP[size];

  // Shared values
  const time = useSharedValue(0);
  const ringScale = useSharedValue(1);
  const ringOpacity = useSharedValue(0.4);
  const bodyY = useSharedValue(0);
  const bodyScale = useSharedValue(1);
  const bodyRotate = useSharedValue(0);

  const eyeRy = useSharedValue(3.5);
  const eyeRx = useSharedValue(3);
  const pupilCxL = useSharedValue(12);
  const pupilCxR = useSharedValue(24);

  useEffect(() => {
    // Perpetual avatar state-machine animations — six distinct living
    // motion patterns (idle / listening / thinking / speaking / alert /
    // success). Same exception class as PRESETS.shimmer and the other
    // documented perpetual loops (mandala rotation, orb float, EmptyState
    // float, GlobalOrb pulse rings, typing dots, spinners). Durations and
    // easings here are content — the rhythm of an AI face being "alive" —
    // not brand timing.
    // Reset all animations when state changes
    time.value = 0;

    if (state === 'idle') {
      ringScale.value = withRepeat(withSequence(withTiming(1.05, { duration: 1500, easing: Easing.inOut(Easing.ease) }), withTiming(1, { duration: 1500, easing: Easing.inOut(Easing.ease) })), -1, true);
      ringOpacity.value = withRepeat(withSequence(withTiming(0.7, { duration: 1500 }), withTiming(0.4, { duration: 1500 })), -1, true);
      bodyY.value = withRepeat(withSequence(withTiming(-2, { duration: 1500, easing: Easing.inOut(Easing.ease) }), withTiming(0, { duration: 1500, easing: Easing.inOut(Easing.ease) })), -1, true);
      bodyScale.value = withTiming(1, { duration: 300 });
      bodyRotate.value = withTiming(0, { duration: 300 });

      eyeRy.value = withRepeat(withSequence(withTiming(3, { duration: 1500 }), withTiming(3.5, { duration: 1500 })), -1, true);
      eyeRx.value = withTiming(3, { duration: 300 });
      pupilCxL.value = withTiming(12, { duration: 300 });
      pupilCxR.value = withTiming(24, { duration: 300 });
    }
    else if (state === 'listening') {
      ringScale.value = withRepeat(withSequence(withTiming(1.08, { duration: 1500 }), withTiming(1, { duration: 1500 })), -1, true);
      ringOpacity.value = withRepeat(withSequence(withTiming(0.9, { duration: 1500 }), withTiming(0.5, { duration: 1500 })), -1, true);
      bodyY.value = withTiming(0, { duration: 300 });
      bodyScale.value = withRepeat(withSequence(withTiming(1.04, { duration: 1500 }), withTiming(1, { duration: 1500 })), -1, true);
      bodyRotate.value = withTiming(0, { duration: 300 });

      eyeRy.value = withTiming(3.5, { duration: 300 });
      eyeRx.value = withTiming(3, { duration: 300 });
      pupilCxL.value = withTiming(12, { duration: 300 });
      pupilCxR.value = withTiming(24, { duration: 300 });
    }
    else if (state === 'thinking') {
      time.value = withRepeat(withTiming(1, { duration: 1500, easing: Easing.linear }), -1, false);
      ringScale.value = withRepeat(withSequence(withTiming(1.1, { duration: 600 }), withTiming(1, { duration: 600 })), -1, true);
      ringOpacity.value = withRepeat(withSequence(withTiming(0.8, { duration: 600 }), withTiming(0.3, { duration: 600 })), -1, true);
      bodyY.value = withTiming(0, { duration: 300 });
      bodyScale.value = withTiming(1, { duration: 300 });
      bodyRotate.value = withRepeat(withSequence(withTiming(2, { duration: 375 }), withTiming(-2, { duration: 750 }), withTiming(0, { duration: 375 })), -1, true);

      eyeRy.value = withRepeat(withSequence(withTiming(1, { duration: 750 }), withTiming(3.5, { duration: 750 })), -1, true);
      eyeRx.value = withTiming(3, { duration: 300 });
      pupilCxL.value = withRepeat(withSequence(withTiming(13, { duration: 500 }), withTiming(11, { duration: 1000 }), withTiming(12, { duration: 500 })), -1, true);
      pupilCxR.value = withRepeat(withSequence(withTiming(25, { duration: 500 }), withTiming(23, { duration: 1000 }), withTiming(24, { duration: 500 })), -1, true);
    }
    else if (state === 'speaking') {
      time.value = withRepeat(withTiming(1, { duration: 1500, easing: Easing.linear }), -1, false);
      ringScale.value = withRepeat(withSequence(withTiming(1.12, { duration: 1500 }), withTiming(1, { duration: 1500 })), -1, true);
      ringOpacity.value = withRepeat(withSequence(withTiming(1, { duration: 1500 }), withTiming(0.5, { duration: 1500 })), -1, true);
      bodyY.value = withTiming(0, { duration: 300 });
      bodyScale.value = withTiming(1, { duration: 300 });
      bodyRotate.value = withTiming(0, { duration: 300 });

      eyeRy.value = withTiming(3.5, { duration: 300 });
      eyeRx.value = withTiming(3, { duration: 300 });
      pupilCxL.value = withTiming(12, { duration: 300 });
      pupilCxR.value = withTiming(24, { duration: 300 });
    }
    else if (state === 'alert') {
      ringScale.value = withRepeat(withSequence(withTiming(1.15, { duration: 300 }), withTiming(1, { duration: 300 })), -1, true);
      ringOpacity.value = withRepeat(withSequence(withTiming(1, { duration: 300 }), withTiming(0.6, { duration: 300 })), -1, true);
      bodyY.value = withRepeat(withSequence(withTiming(-6, { duration: 250 }), withTiming(0, { duration: 250 })), -1, true);
      bodyScale.value = withRepeat(withSequence(withTiming(1.08, { duration: 250 }), withTiming(1, { duration: 250 })), -1, true);
      bodyRotate.value = withTiming(0, { duration: 300 });

      eyeRy.value = withTiming(4.5, { duration: 300 });
      eyeRx.value = withTiming(3.5, { duration: 300 });
      pupilCxL.value = withTiming(12, { duration: 300 });
      pupilCxR.value = withTiming(24, { duration: 300 });
    }
    else if (state === 'success') {
      time.value = withTiming(1, { duration: 800 });
      ringScale.value = withSequence(withTiming(1.2, { duration: 300 }), withTiming(1, { duration: 300 }));
      ringOpacity.value = withTiming(1, { duration: 300 });
      bodyY.value = withTiming(0, { duration: 300 });
      bodyScale.value = withSequence(withTiming(1.15, { duration: 300 }), withTiming(1, { duration: 300 }));
      bodyRotate.value = withTiming(0, { duration: 300 });

      eyeRy.value = withSequence(withTiming(1.5, { duration: 300 }), withTiming(3.5, { duration: 300 }));
      eyeRx.value = withSequence(withTiming(3.5, { duration: 300 }), withTiming(3, { duration: 300 }));
      pupilCxL.value = withTiming(12, { duration: 300 });
      pupilCxR.value = withTiming(24, { duration: 300 });
    }

  }, [state]);

  const outerGlowStyle = useAnimatedStyle(() => {
    return {
      opacity: ringOpacity.value,
      transform: [{ scale: ringScale.value }],
    };
  });

  const bodyStyle = useAnimatedStyle(() => {
    return {
      transform: [
        { translateY: bodyY.value },
        { scale: bodyScale.value },
        { rotate: `${bodyRotate.value}deg` }
      ],
    };
  });

  const eyeProps = useAnimatedProps(() => ({
    ry: eyeRy.value,
    rx: eyeRx.value,
  }));
  const pupilLeftProps = useAnimatedProps(() => ({
    cx: pupilCxL.value,
  }));
  const pupilRightProps = useAnimatedProps(() => ({
    cx: pupilCxR.value,
  }));

  const mouthPath = useAnimatedProps(() => {
    if (state === 'speaking') {
      const v = interpolate(time.value, [0, 0.25, 0.5, 0.75, 1], [27, 24, 28, 24, 27], Extrapolation.CLAMP);
      return { d: `M12 23 Q18 ${v} 24 23` }; // approximated path morph
    } else if (state === 'success') {
      return { d: 'M10 22 Q18 30 26 22' };
    } else if (state === 'alert') {
      return { d: 'M13 25 Q18 22 23 25' };
    } else if (state === 'thinking') {
      const v = Math.sin(time.value * Math.PI * 2) > 0 ? 24 : 25;
      return { d: `M14 24 Q18 ${v} 22 24` };
    }
    return { d: 'M12 23 Q18 27 24 23' };
  });

  return (
    <View style={[styles.container, { width: s.ring, height: s.ring }, style]}>
      {/* Outer glow ring */}
      <Animated.View style={[StyleSheet.absoluteFill, outerGlowStyle]}>
        <Svg width="100%" height="100%">
          <Defs>
            <RadialGradient id="glow" cx="50%" cy="50%" r="50%" fx="50%" fy="50%">
              <Stop offset="0%" stopColor="#BF9B51" stopOpacity="0.18" />
              <Stop offset="70%" stopColor="#BF9B51" stopOpacity="0" />
            </RadialGradient>
          </Defs>
          <Circle cx="50%" cy="50%" r="50%" fill="url(#glow)" />
        </Svg>
      </Animated.View>

      {/* Orbiting dots (thinking state) */}
      {state === 'thinking' &&
        [0, 1, 2].map((i) => (
          <OrbitDot
            key={`orbit-${i}`}
            index={i}
            time={time}
            containerSize={s.container}
            dotSize={s.dot}
          />
        ))}

      {/* Ripple rings (speaking state) */}
      {state === 'speaking' &&
        [0, 1].map((i) => (
          <Ripple
            key={`ripple-${i}`}
            index={i}
            time={time}
            containerSize={s.container}
          />
        ))}

      {/* Main avatar body */}
      <Animated.View
        style={[
          styles.bodyContainer,
          {
            width: s.container,
            height: s.container,
          },
          bodyStyle,
        ]}
      >
        <Svg width="100%" height="100%">
          <Defs>
            <LinearGradient id="bodyGrad" x1="0%" y1="0%" x2="100%" y2="100%">
              <Stop offset="0%" stopColor="#BF9B51" />
              <Stop offset="50%" stopColor="#A67C3D" />
              <Stop offset="100%" stopColor="#8B6530" />
            </LinearGradient>
            <LinearGradient id="shineGrad" x1="0%" y1="0%" x2="0%" y2="100%">
              <Stop offset="0%" stopColor={colors.inverseText} stopOpacity="0.5" />
              <Stop offset="100%" stopColor={colors.inverseText} stopOpacity="0" />
            </LinearGradient>
          </Defs>
          <Circle cx="50%" cy="50%" r="50%" fill="url(#bodyGrad)" />
          {/* Inner shine */}
          <Path d={`M0,${s.container/2} A${s.container/2},${s.container/2} 0 0,1 ${s.container},${s.container/2} L${s.container},0 L0,0 Z`} fill="url(#shineGrad)" opacity="0.3" />
        </Svg>

        <View style={StyleSheet.absoluteFill}>
          {/* Face */}
          <AnimatedSvg width={s.face} height={s.face} viewBox="0 0 36 36" style={{ alignSelf: 'center', marginTop: (s.container - s.face) / 2 }}>
            <AnimatedEllipse cx="12" cy="14" animatedProps={eyeProps as any} fill={colors.inverseText} />
            <AnimatedEllipse cx="24" cy="14" animatedProps={eyeProps as any} fill={colors.inverseText} />

            <AnimatedCircle cy="14" r="1.5" fill="#5C3D1E" animatedProps={pupilLeftProps as any} />
            <AnimatedCircle cy="14" r="1.5" fill="#5C3D1E" animatedProps={pupilRightProps as any} />

            <AnimatedPath animatedProps={mouthPath as any} stroke={colors.inverseText} strokeWidth="2" strokeLinecap="round" fill="none" />
          </AnimatedSvg>
        </View>
      </Animated.View>

      {/* Success sparkles */}
      {state === 'success' &&
        [0, 1, 2, 3, 4, 5].map((i) => (
          <Sparkle
            key={`sparkle-${i}`}
            index={i}
            time={time}
            containerSize={s.container}
            dotSize={s.dot}
          />
        ))}

      {/* Alert Indicator */}
      {state === 'alert' && (
        <Animated.View style={[styles.alertBadge, { width: s.dot * 3, height: s.dot * 3, top: (s.ring - s.container)/2 - 4, right: (s.ring - s.container)/2 - 4 }]}>
          {/* simple alert red dot */}
        </Animated.View>
      )}

    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    alignItems: 'center',
    justifyContent: 'center',
  },
  orbitDot: {
    position: 'absolute',
    borderRadius: 9999,
    backgroundColor: '#735B28', // using primary var manually
  },
  ripple: {
    position: 'absolute',
    borderRadius: 9999,
    borderWidth: 1,
    borderColor: 'rgba(115,91,40,0.3)',
  },
  bodyContainer: {
    borderRadius: 9999,
    overflow: 'hidden',
    shadowColor: '#BF9B51',
    shadowOffset: { width: 0, height: 0 },
    shadowOpacity: 0.2,
    shadowRadius: 20,
    elevation: 5, // For Android (though colored shadows are harder there, we rely on SVG gradients)
  },
  sparkle: {
    position: 'absolute',
    borderRadius: 9999,
    backgroundColor: '#735B28',
  },
  alertBadge: {
    position: 'absolute',
    borderRadius: 9999,
    backgroundColor: colors.danger,
  }
});
