import React from 'react';
import { StyleSheet, Pressable, View } from 'react-native';
import Animated, {
  useSharedValue,
  useAnimatedStyle,
  withRepeat,
  withTiming,
  withSequence,
  withDelay,
} from 'react-native-reanimated';
import { MessageCircle } from 'lucide-react-native';
import { useRouter } from 'expo-router';
import Svg, { Defs, RadialGradient, Stop, Circle, LinearGradient } from 'react-native-svg';
import { colors } from '@/src/theme/tokens';
import { PRESETS } from '@/src/animations';

export function GlobalOrb() {
  const router = useRouter();

  // Three layered pulse rings + an inner shine. Each ring keeps a non-zero
  // floor opacity so the glow is always perceptible instead of fading to 0.
  const ring1Scale = useSharedValue(1);
  const ring1Op = useSharedValue(0.85);

  const ring2Scale = useSharedValue(1);
  const ring2Op = useSharedValue(0.55);

  const ring3Scale = useSharedValue(1);
  const ring3Op = useSharedValue(0.35);

  const glowOp = useSharedValue(0.5);

  React.useEffect(() => {
    // Perpetual ambient pulse system — three rings + inner shine, each
    // looping forever with staggered phases. Same exception class as
    // PRESETS.shimmer (durations and delays here are content/breathing
    // rate, not brand timing). easing.inOut from the shimmer preset
    // gives the smooth in/out feel; matches the convention used by the
    // typing dots, the EmptyState icon float, and the VaultPinGate
    // floating icon.
    const ease = PRESETS.shimmer.easing;

    // Ring 1 — tight, bright (2.5s loop, no delay)
    ring1Scale.value = withRepeat(
      withSequence(
        withTiming(1.5, { duration: 1250, easing: ease }),
        withTiming(1, { duration: 1250, easing: ease }),
      ),
      -1,
      false,
    );
    ring1Op.value = withRepeat(
      withSequence(
        withTiming(0.3, { duration: 1250, easing: ease }),
        withTiming(0.85, { duration: 1250, easing: ease }),
      ),
      -1,
      false,
    );

    // Ring 2 — medium expansion (delay 0.6s)
    ring2Scale.value = withDelay(
      600,
      withRepeat(
        withSequence(
          withTiming(1.85, { duration: 1250, easing: ease }),
          withTiming(1, { duration: 1250, easing: ease }),
        ),
        -1,
        false,
      ),
    );
    ring2Op.value = withDelay(
      600,
      withRepeat(
        withSequence(
          withTiming(0.2, { duration: 1250, easing: ease }),
          withTiming(0.7, { duration: 1250, easing: ease }),
        ),
        -1,
        false,
      ),
    );

    // Ring 3 — widest, softest (delay 1.2s) — adds breathing halo depth
    ring3Scale.value = withDelay(
      1200,
      withRepeat(
        withSequence(
          withTiming(2.25, { duration: 1400, easing: ease }),
          withTiming(1, { duration: 1400, easing: ease }),
        ),
        -1,
        false,
      ),
    );
    ring3Op.value = withDelay(
      1200,
      withRepeat(
        withSequence(
          withTiming(0.1, { duration: 1400, easing: ease }),
          withTiming(0.5, { duration: 1400, easing: ease }),
        ),
        -1,
        false,
      ),
    );

    // Inner shine — brighter peak for a more alive highlight
    glowOp.value = withRepeat(
      withSequence(
        withTiming(0.9, { duration: 1500, easing: ease }),
        withTiming(0.5, { duration: 1500, easing: ease }),
      ),
      -1,
      false,
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Named animated styles — replaces the previous getStyle helper that
  // called useAnimatedStyle inline. Explicit named hooks at component
  // top make the rules-of-hooks order obvious.
  const ring1Style = useAnimatedStyle(() => ({
    transform: [{ scale: ring1Scale.value }],
    opacity: ring1Op.value,
  }));
  const ring2Style = useAnimatedStyle(() => ({
    transform: [{ scale: ring2Scale.value }],
    opacity: ring2Op.value,
  }));
  const ring3Style = useAnimatedStyle(() => ({
    transform: [{ scale: ring3Scale.value }],
    opacity: ring3Op.value,
  }));
  const glowStyle = useAnimatedStyle(() => ({ opacity: glowOp.value }));

  return (
    <View style={styles.positionWrapper} pointerEvents="box-none">
      <Pressable
        onPress={() => router.push('/(app)/(tabs)/ai-chat' as any)}
        style={styles.orbButton}
      >
        {/* Outer-most ring (widest, softest) rendered first so inner rings layer on top */}
        <Animated.View style={[styles.ring, styles.ring3, ring3Style]} />
        <Animated.View style={[styles.ring, styles.ring2, ring2Style]} />
        <Animated.View style={[styles.ring, styles.ring1, ring1Style]} />

        <View style={[StyleSheet.absoluteFill, { borderRadius: 30, overflow: 'hidden' }]}>
          <Svg width="100%" height="100%">
            <Defs>
              <LinearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                <Stop offset="0%" stopColor={colors.primary} />
                <Stop offset="100%" stopColor={colors.primaryPressed} />
              </LinearGradient>
            </Defs>
            <Circle cx="30" cy="30" r="30" fill="url(#bgGrad)" />
          </Svg>
        </View>

        <Animated.View style={[StyleSheet.absoluteFill, { padding: 4 }, glowStyle]}>
           <View style={{ flex: 1, borderRadius: 30, overflow: 'hidden' }}>
             <Svg width="100%" height="100%">
               <Defs>
                 <RadialGradient id="innerGlow" cx="50%" cy="50%" r="50%" fx="50%" fy="50%">
                   <Stop offset="0%" stopColor={colors.inverseText} stopOpacity="0.45" />
                   <Stop offset="70%" stopColor={colors.inverseText} stopOpacity="0" />
                 </RadialGradient>
               </Defs>
               <Circle cx="50%" cy="50%" r="50%" fill="url(#innerGlow)" />
             </Svg>
           </View>
        </Animated.View>

        <MessageCircle color={colors.inverseText} size={24} style={{ zIndex: 10 }} />
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  positionWrapper: {
    ...StyleSheet.absoluteFillObject,
    justifyContent: 'flex-end',
    alignItems: 'center',
    paddingBottom: 88,
    zIndex: 50,
  },
  orbButton: {
    width: 60,
    height: 60,
    borderRadius: 30,
    justifyContent: 'center',
    alignItems: 'center',
    shadowColor: colors.primary,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.55,
    shadowRadius: 28,
    elevation: 10,
  },
  ring: {
    ...StyleSheet.absoluteFillObject,
    borderRadius: 30,
  },
  ring1: {
    borderWidth: 3,
    borderColor: 'rgba(200,169,110,0.75)',
  },
  ring2: {
    borderWidth: 2.5,
    borderColor: 'rgba(200,169,110,0.55)',
  },
  ring3: {
    borderWidth: 2,
    borderColor: 'rgba(200,169,110,0.4)',
  }
});
