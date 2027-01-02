import React, { useEffect, useRef, useMemo } from 'react';
import { View, Animated, Easing, StyleSheet } from 'react-native';

const MODE_PALETTE = {
  idle: { main: '#27e6ff', core: 'rgba(90,235,255,0.55)', accent: '#ffb347', speed: 1 },
  listening: { main: '#5effe0', core: 'rgba(120,255,225,0.70)', accent: '#27e6ff', speed: 0.75 },
  thinking: { main: '#ffc857', core: 'rgba(255,205,110,0.75)', accent: '#ff8a3d', speed: 0.55 },
  speaking: { main: '#9df6ff', core: 'rgba(200,252,255,0.85)', accent: '#ffb347', speed: 0.65 },
};

export default function Hologram({ size = 280, mode = 'idle', pulseKey = 0 }) {
  const palette = MODE_PALETTE[mode] || MODE_PALETTE.idle;
  const spin1 = useRef(new Animated.Value(0)).current;
  const spin2 = useRef(new Animated.Value(0)).current;
  const spin3 = useRef(new Animated.Value(0)).current;
  const pulse = useRef(new Animated.Value(0)).current;
  const corePulse = useRef(new Animated.Value(0)).current;
  const burst = useRef(new Animated.Value(0)).current;

  const center = size / 2;
  const outerDots = useMemo(() => {
    const count = 56;
    const R = size * 0.455;
    return Array.from({ length: count }).map((_, i) => {
      const a = (i * Math.PI * 2) / count;
      const rr = R * (0.91 + 0.09 * Math.sin(i * 2.3));
      const dot = i % 13 === 0 ? 3.2 : i % 5 === 0 ? 2.6 : 1.8;
      return {
        key: `dot-${i}`,
        left: center + Math.cos(a) * rr - dot / 2,
        top: center + Math.sin(a) * rr - dot / 2,
        size: dot,
        color: i % 13 === 0 ? palette.accent : i % 6 === 0 ? '#e8fdff' : palette.main,
        opacity: 0.35 + 0.55 * Math.abs(Math.sin(i * 1.7)),
      };
    });
  }, [size, center, palette.main, palette.accent]);

  const segments = useMemo(() => {
    const count = 24;
    const R = size * 0.405;
    const len = size * 0.055;
    const thick = Math.max(2, size * 0.011);
    return Array.from({ length: count }).map((_, i) => {
      const deg = (i * 360) / count;
      const rad = (deg * Math.PI) / 180;
      return {
        key: `seg-${i}`,
        left: center + Math.cos(rad) * R - len / 2,
        top: center + Math.sin(rad) * R - thick / 2,
        width: len,
        height: thick,
        color: i % 4 === 0 ? '#e8fdff' : palette.main,
        opacity: i % 4 === 0 ? 0.92 : 0.48,
        rotate: `${deg + 90}deg`,
      };
    });
  }, [size, center, palette.main]);

  const bandSegments = useMemo(() => {
    const count = 14;
    const R = size * 0.345;
    const len = size * 0.085;
    const thick = Math.max(3, size * 0.018);
    return Array.from({ length: count }).map((_, i) => {
      const deg = (i * 360) / count;
      const rad = (deg * Math.PI) / 180;
      const accent = i === 2 || i === 9;
      return {
        key: `band-${i}`,
        left: center + Math.cos(rad) * R - len / 2,
        top: center + Math.sin(rad) * R - thick / 2,
        width: len,
        height: thick,
        color: accent ? palette.accent : i % 3 === 0 ? '#c9fbff' : palette.main,
        opacity: accent ? 0.9 : i % 3 === 0 ? 0.85 : 0.5,
        rotate: `${deg + 90}deg`,
      };
    });
  }, [size, center, palette.main, palette.accent]);

  const coreD = size * 0.34;

  useEffect(() => {
    const sp = palette.speed;
    spin1.setValue(0);
    spin2.setValue(0);
    spin3.setValue(0);
    const duration1 = 19000 * sp;
    const duration2 = 11000 * sp;
    const duration3 = 6000 * sp;
    const a1 = Animated.loop(Animated.timing(spin1, {
      toValue: 1, duration: duration1, easing: Easing.linear, useNativeDriver: true,
    }));
    const a2 = Animated.loop(Animated.timing(spin2, {
      toValue: 1, duration: duration2, easing: Easing.linear, useNativeDriver: true,
    }));
    const a3 = Animated.loop(Animated.timing(spin3, {
      toValue: 1, duration: duration3, easing: Easing.linear, useNativeDriver: true,
    }));
    a1.start();
    a2.start();
    a3.start();
    return () => {
      a1.stop();
      a2.stop();
      a3.stop();
    };
  }, [mode, palette.speed, spin1, spin2, spin3]);

  useEffect(() => {
    pulse.setValue(0);
    const loop = Animated.loop(Animated.sequence([
      Animated.timing(pulse, {
        toValue: 1, duration: 1800, easing: Easing.inOut(Easing.sin), useNativeDriver: true,
      }),
      Animated.timing(pulse, {
        toValue: 0, duration: 1800, easing: Easing.inOut(Easing.sin), useNativeDriver: true,
      }),
    ]));
    loop.start();
    return () => loop.stop();
  }, [pulse]);

  useEffect(() => {
    corePulse.setValue(0);
    const loop = Animated.loop(Animated.sequence([
      Animated.timing(corePulse, {
        toValue: 1, duration: 1400, easing: Easing.inOut(Easing.quad), useNativeDriver: true,
      }),
      Animated.timing(corePulse, {
        toValue: 0, duration: 1400, easing: Easing.inOut(Easing.quad), useNativeDriver: true,
      }),
    ]));
    loop.start();
    return () => loop.stop();
  }, [corePulse]);

  useEffect(() => {
    if (!pulseKey) return;
    burst.setValue(0);
    Animated.sequence([
      Animated.timing(burst, {
        toValue: 0.35, duration: 120, easing: Easing.out(Easing.quad), useNativeDriver: true,
      }),
      Animated.timing(burst, {
        toValue: 1, duration: 900, easing: Easing.out(Easing.cubic), useNativeDriver: true,
      }),
    ]).start();
  }, [pulseKey, burst]);

  const rot1 = spin1.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '360deg'] });
  const rot2 = spin2.interpolate({ inputRange: [0, 1], outputRange: ['360deg', '0deg'] });
  const rot3 = spin3.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '360deg'] });
  const scaleGlow = pulse.interpolate({ inputRange: [0, 1], outputRange: [0.94, 1.06] });
  const opacityGlow = pulse.interpolate({ inputRange: [0, 1], outputRange: [0.48, 0.9] });
  const scaleCore = corePulse.interpolate({ inputRange: [0, 1], outputRange: [0.9, 1.12] });
  const opacityCore = corePulse.interpolate({ inputRange: [0, 1], outputRange: [0.65, 1] });
  const burstScale = burst.interpolate({ inputRange: [0, 1], outputRange: [0.55, 1.55] });
  const burstOpacity = burst.interpolate({ inputRange: [0, 0.35, 1], outputRange: [0, 0.75, 0] });

  return (
    <View style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }} pointerEvents="none">
      {/* Глубокое свечение */}
      <Animated.View
        style={[
          styles.glow,
          {
            width: size,
            height: size,
            borderRadius: size / 2,
            backgroundColor: palette.core,
            opacity: opacityGlow,
            transform: [{ scale: scaleGlow }],
          },
        ]}
      />
      <View
        style={[
          styles.glow,
          {
            width: size * 0.78,
            height: size * 0.78,
            borderRadius: size * 0.39,
            backgroundColor: 'rgba(0,8,16,0.65)',
            borderWidth: 1,
            borderColor: palette.main,
            opacity: 0.35,
          },
        ]}
      />

      {/* Внешнее облако частиц */}
      <Animated.View
        style={[
          styles.layer,
          { width: size, height: size, transform: [{ rotate: rot1 }] },
        ]}
      >
        {outerDots.map((d) => (
          <View
            key={d.key}
            style={{
              position: 'absolute',
              left: d.left,
              top: d.top,
              width: d.size,
              height: d.size,
              borderRadius: d.size / 2,
              backgroundColor: d.color,
              opacity: d.opacity,
            }}
          />
        ))}
      </Animated.View>

      {/* Сегментированное кольцо (обратное вращение) */}
      <Animated.View
        style={[
          styles.layer,
          { width: size, height: size, transform: [{ rotate: rot2 }] },
        ]}
      >
        {segments.map((s) => (
          <View
            key={s.key}
            style={{
              position: 'absolute',
              left: s.left,
              top: s.top,
              width: s.width,
              height: s.height,
              borderRadius: s.height,
              backgroundColor: s.color,
              opacity: s.opacity,
              transform: [{ rotate: s.rotate }],
            }}
          />
        ))}
      </Animated.View>

      {/* Внутренняя энергетическая полоса */}
      <Animated.View
        style={[
          styles.layer,
          { width: size, height: size, transform: [{ rotate: rot1 }] },
        ]}
      >
        {bandSegments.map((s) => (
          <View
            key={s.key}
            style={{
              position: 'absolute',
              left: s.left,
              top: s.top,
              width: s.width,
              height: s.height,
              borderRadius: s.height,
              backgroundColor: s.color,
              opacity: s.opacity,
              transform: [{ rotate: s.rotate }],
            }}
          />
        ))}
      </Animated.View>

      {/* Сканирующий луч */}
      <Animated.View
        style={[
          styles.layer,
          { width: size, height: size, transform: [{ rotate: rot3 }] },
        ]}
      >
        <View
          style={{
            position: 'absolute',
            left: center - 1.2,
            top: center - size * 0.47,
            width: 2.4,
            height: size * 0.17,
            borderRadius: 2,
            backgroundColor: palette.main,
            opacity: 0.75,
          }}
        />
        <View
          style={{
            position: 'absolute',
            left: center - 3,
            top: center - size * 0.34,
            width: 6,
            height: 6,
            borderRadius: 3,
            backgroundColor: '#f2fdff',
            opacity: 0.95,
          }}
        />
      </Animated.View>

      {/* Тонкие концентрические кольца */}
      <View
        style={[
          styles.ring,
          {
            width: size * 0.8,
            height: size * 0.8,
            borderRadius: size * 0.4,
            borderColor: palette.main,
            opacity: 0.35,
          },
        ]}
      />
      <View
        style={[
          styles.ring,
          {
            width: size * 0.6,
            height: size * 0.6,
            borderRadius: size * 0.3,
            borderColor: palette.main,
            opacity: 0.45,
            borderStyle: 'dashed',
          },
        ]}
      />

      {/* Сетчатое ядро-сфера */}
      <View
        style={{
          position: 'absolute',
          width: coreD,
          height: coreD,
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        <View
          style={{
            position: 'absolute',
            width: coreD,
            height: coreD,
            borderRadius: coreD / 2,
            backgroundColor: 'rgba(2,14,24,0.72)',
            borderWidth: 1,
            borderColor: palette.main,
            opacity: 0.75,
          }}
        />
        <Animated.View
          style={{
            position: 'absolute',
            width: coreD,
            height: coreD,
            alignItems: 'center',
            justifyContent: 'center',
            transform: [{ rotate: rot2 }],
          }}
        >
          {[0, 60, 120].map((deg) => (
            <View
              key={deg}
              style={{
                position: 'absolute',
                width: coreD * 0.92,
                height: coreD * 0.92,
                borderRadius: coreD * 0.46,
                borderWidth: 1,
                borderColor: palette.main,
                opacity: 0.28,
                transform: [{ rotate: `${deg}deg` }, { scaleY: 0.34 }],
              }}
            />
          ))}
        </Animated.View>
        <Animated.View
          style={{
            width: coreD * 0.42,
            height: coreD * 0.42,
            borderRadius: coreD * 0.21,
            backgroundColor: palette.core,
            opacity: opacityCore,
            transform: [{ scale: scaleCore }],
          }}
        />
        <View
          style={{
            position: 'absolute',
            width: coreD * 0.18,
            height: coreD * 0.18,
            borderRadius: coreD * 0.09,
            backgroundColor: '#eaffff',
            opacity: 0.85,
          }}
        />
      </View>

      {/* Волна-вспышка при ответе/команде */}
      <Animated.View
        style={[
          styles.ring,
          {
            width: size * 0.82,
            height: size * 0.82,
            borderRadius: size * 0.41,
            borderColor: palette.main,
            borderWidth: 2,
            opacity: burstOpacity,
            transform: [{ scale: burstScale }],
          },
        ]}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  glow: {
    position: 'absolute',
  },
  layer: {
    position: 'absolute',
    left: 0,
    top: 0,
  },
  ring: {
    position: 'absolute',
    borderWidth: 1,
  },
});
