import { motion, AnimatePresence } from 'motion/react';

export type ClarityAIState = 'idle' | 'listening' | 'thinking' | 'speaking' | 'alert' | 'success';
export type ClarityAISize = 'xs' | 'sm' | 'md' | 'lg';

interface ClarityAIAvatarProps {
  size?: ClarityAISize;
  state?: ClarityAIState;
  className?: string;
}

const SIZE_MAP: Record<ClarityAISize, { container: number; face: number; dot: number; ring: number }> = {
  xs: { container: 24, face: 14, dot: 2, ring: 28 },
  sm: { container: 32, face: 18, dot: 2.5, ring: 38 },
  md: { container: 48, face: 26, dot: 3, ring: 56 },
  lg: { container: 64, face: 36, dot: 4, ring: 76 },
};

export function ClarityAIAvatar({ size = 'md', state = 'idle', className = '' }: ClarityAIAvatarProps) {
  const s = SIZE_MAP[size];

  return (
    <div
      className={`relative inline-flex items-center justify-center ${className}`}
      style={{ width: s.ring, height: s.ring }}
    >
      {/* Outer glow ring — warm gold */}
      <motion.div
        className="absolute inset-0 rounded-full"
        style={{
          background: 'radial-gradient(circle, rgba(191,155,81,0.18) 0%, transparent 70%)',
        }}
        animate={
          state === 'idle'
            ? { opacity: [0.4, 0.7, 0.4], scale: [1, 1.05, 1] }
            : state === 'listening'
            ? { opacity: [0.5, 0.9, 0.5], scale: [1, 1.08, 1] }
            : state === 'thinking'
            ? { opacity: [0.3, 0.8, 0.3], scale: [1, 1.1, 1] }
            : state === 'speaking'
            ? { opacity: [0.5, 1, 0.5], scale: [1, 1.12, 1] }
            : state === 'alert'
            ? { opacity: [0.6, 1, 0.6], scale: [1, 1.15, 1] }
            : { opacity: 1, scale: [1, 1.2, 1] }
        }
        transition={{
          duration: state === 'thinking' ? 1.2 : state === 'alert' ? 0.6 : 3,
          repeat: Infinity,
          ease: 'easeInOut',
        }}
      />

      {/* Orbiting dots (thinking state) */}
      <AnimatePresence>
        {state === 'thinking' && (
          <>
            {[0, 1, 2].map((i) => (
              <motion.div
                key={`orbit-${i}`}
                className="absolute rounded-full bg-primary"
                initial={{ opacity: 0, scale: 0 }}
                animate={{
                  opacity: [0.4, 1, 0.4],
                  scale: [0.8, 1, 0.8],
                  rotate: 360,
                }}
                exit={{ opacity: 0, scale: 0 }}
                transition={{
                  rotate: { duration: 1.5, repeat: Infinity, ease: 'linear', delay: i * 0.5 },
                  opacity: { duration: 1.5, repeat: Infinity, ease: 'easeInOut', delay: i * 0.5 },
                  scale: { duration: 1.5, repeat: Infinity, ease: 'easeInOut', delay: i * 0.5 },
                }}
                style={{
                  width: s.dot,
                  height: s.dot,
                  originX: '50%',
                  originY: '50%',
                  left: '50%',
                  top: '50%',
                  marginLeft: -s.dot / 2,
                  marginTop: -(s.container / 2 + s.dot * 2),
                  transformOrigin: `${s.dot / 2}px ${s.container / 2 + s.dot * 2}px`,
                }}
              />
            ))}
          </>
        )}
      </AnimatePresence>

      {/* Ripple rings (speaking state) */}
      <AnimatePresence>
        {state === 'speaking' && (
          <>
            {[0, 1].map((i) => (
              <motion.div
                key={`ripple-${i}`}
                className="absolute rounded-full border border-primary/30"
                style={{
                  width: s.container,
                  height: s.container,
                  left: '50%',
                  top: '50%',
                  marginLeft: -s.container / 2,
                  marginTop: -s.container / 2,
                }}
                initial={{ scale: 1, opacity: 0.6 }}
                animate={{ scale: [1, 1.6], opacity: [0.5, 0] }}
                exit={{ opacity: 0 }}
                transition={{
                  duration: 1.5,
                  repeat: Infinity,
                  delay: i * 0.7,
                  ease: 'easeOut',
                }}
              />
            ))}
          </>
        )}
      </AnimatePresence>

      {/* Main avatar body — gold/cream lotus feel */}
      <motion.div
        className="relative rounded-full flex items-center justify-center overflow-hidden"
        style={{
          width: s.container,
          height: s.container,
          background: 'linear-gradient(135deg, #BF9B51 0%, #A67C3D 50%, #8B6530 100%)',
          boxShadow: '0 0 20px rgba(191,155,81,0.2), inset 0 -2px 4px rgba(0,0,0,0.15)',
        }}
        animate={
          state === 'idle'
            ? { y: [0, -2, 0], scale: 1 }
            : state === 'listening'
            ? { y: 0, scale: [1, 1.04, 1] }
            : state === 'thinking'
            ? { y: 0, scale: 1, rotate: [0, 2, -2, 0] }
            : state === 'alert'
            ? { y: [0, -6, 0], scale: [1, 1.08, 1] }
            : state === 'success'
            ? { y: 0, scale: [1, 1.15, 1] }
            : { y: 0, scale: 1 }
        }
        transition={{
          duration: state === 'idle' ? 3 : state === 'alert' ? 0.5 : state === 'success' ? 0.6 : 1.5,
          repeat: state === 'success' ? 0 : Infinity,
          ease: 'easeInOut',
        }}
      >
        {/* Inner shine */}
        <div
          className="absolute top-0 left-0 right-0 rounded-full opacity-30"
          style={{
            height: '45%',
            background: 'linear-gradient(180deg, rgba(255,255,255,0.5) 0%, transparent 100%)',
          }}
        />

        {/* Face */}
        <svg
          width={s.face}
          height={s.face}
          viewBox="0 0 36 36"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          className="relative z-10"
        >
          {/* Eyes */}
          <motion.ellipse
            cx="12"
            cy="14"
            fill="white"
            animate={
              state === 'thinking'
                ? { ry: [3.5, 1, 3.5], rx: [3, 3, 3] }
                : state === 'success'
                ? { ry: [3.5, 1.5, 3.5], rx: [3, 3.5, 3] }
                : state === 'alert'
                ? { ry: 4.5, rx: 3.5 }
                : { ry: [3.5, 3, 3.5], rx: 3 }
            }
            transition={{
              duration: state === 'thinking' ? 1.5 : 3,
              repeat: Infinity,
              ease: 'easeInOut',
            }}
          />
          <motion.ellipse
            cx="24"
            cy="14"
            fill="white"
            animate={
              state === 'thinking'
                ? { ry: [3.5, 1, 3.5], rx: [3, 3, 3] }
                : state === 'success'
                ? { ry: [3.5, 1.5, 3.5], rx: [3, 3.5, 3] }
                : state === 'alert'
                ? { ry: 4.5, rx: 3.5 }
                : { ry: [3.5, 3, 3.5], rx: 3 }
            }
            transition={{
              duration: state === 'thinking' ? 1.5 : 3,
              repeat: Infinity,
              ease: 'easeInOut',
            }}
          />

          {/* Pupils — warm brown */}
          <motion.circle
            cx="12"
            cy="14"
            r="1.5"
            fill="#5C3D1E"
            animate={
              state === 'thinking'
                ? { cx: [12, 13, 11, 12] }
                : { cx: 12 }
            }
            transition={{ duration: 2, repeat: Infinity, ease: 'easeInOut' }}
          />
          <motion.circle
            cx="24"
            cy="14"
            r="1.5"
            fill="#5C3D1E"
            animate={
              state === 'thinking'
                ? { cx: [24, 25, 23, 24] }
                : { cx: 24 }
            }
            transition={{ duration: 2, repeat: Infinity, ease: 'easeInOut' }}
          />

          {/* Mouth */}
          <motion.path
            stroke="white"
            strokeWidth="2"
            strokeLinecap="round"
            fill="none"
            animate={
              state === 'speaking'
                ? {
                    d: [
                      'M12 23 Q18 27 24 23',
                      'M12 24 Q18 24 24 24',
                      'M12 22 Q18 28 24 22',
                      'M12 24 Q18 24 24 24',
                      'M12 23 Q18 27 24 23',
                    ],
                  }
                : state === 'success'
                ? { d: 'M10 22 Q18 30 26 22' }
                : state === 'alert'
                ? { d: 'M13 25 Q18 22 23 25' }
                : state === 'thinking'
                ? { d: ['M14 24 Q18 24 22 24', 'M14 24 Q18 25 22 24'] }
                : { d: 'M12 23 Q18 27 24 23' }
            }
            transition={{
              duration: state === 'speaking' ? 0.8 : 2,
              repeat: Infinity,
              ease: 'easeInOut',
            }}
          />
        </svg>
      </motion.div>

      {/* Success sparkles */}
      <AnimatePresence>
        {state === 'success' && (
          <>
            {[0, 1, 2, 3, 4, 5].map((i) => {
              const angle = (i * 60) * (Math.PI / 180);
              const radius = s.container * 0.8;
              return (
                <motion.div
                  key={`sparkle-${i}`}
                  className="absolute rounded-full bg-primary"
                  style={{
                    width: s.dot,
                    height: s.dot,
                    left: '50%',
                    top: '50%',
                  }}
                  initial={{ x: 0, y: 0, opacity: 1, scale: 1 }}
                  animate={{
                    x: Math.cos(angle) * radius,
                    y: Math.sin(angle) * radius,
                    opacity: [1, 0],
                    scale: [1, 0],
                  }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.8, delay: i * 0.05, ease: 'easeOut' }}
                />
              );
            })}
          </>
        )}
      </AnimatePresence>

      {/* Alert bounce indicator */}
      <AnimatePresence>
        {state === 'alert' && (
          <motion.div
            className="absolute -top-1 -right-1 rounded-full bg-loss"
            style={{ width: s.dot * 3, height: s.dot * 3 }}
            initial={{ scale: 0 }}
            animate={{ scale: [0, 1.2, 1] }}
            exit={{ scale: 0 }}
            transition={{ duration: 0.4, ease: 'easeOut' }}
          >
            <span
              className="absolute inset-0 flex items-center justify-center text-white font-bold"
              style={{ fontSize: s.dot * 2 }}
            >
              !
            </span>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
