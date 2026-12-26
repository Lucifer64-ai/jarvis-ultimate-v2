/**
 * Дизайн-система J.A.R.V.I.S. Mobile.
 * Единая палитра, отступы, радиусы и типовые стили компонентов.
 */
import { StyleSheet, Platform } from 'react-native';

export const colors = {
  bg: '#070b14',
  bgDeep: '#03060c',
  card: '#101a2c',
  cardAlt: '#0c1424',
  cardPressed: '#16233a',
  border: 'rgba(0, 212, 255, 0.22)',
  borderSoft: 'rgba(120, 160, 200, 0.12)',
  accent: '#00d4ff',
  accentSoft: 'rgba(0, 212, 255, 0.14)',
  accentDark: '#061523',
  text: '#e8f6ff',
  textMuted: '#8aa2bd',
  textDim: '#5d7691',
  success: '#22e584',
  successSoft: 'rgba(34, 229, 132, 0.14)',
  warning: '#ffc857',
  warningSoft: 'rgba(255, 200, 87, 0.14)',
  danger: '#ff5d6c',
  dangerSoft: 'rgba(255, 93, 108, 0.14)',
  input: '#0a1220',
};

export const spacing = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 28,
};

export const radius = {
  sm: 8,
  md: 12,
  lg: 16,
  xl: 22,
  pill: 999,
};

export const typography = {
  title: 22,
  subtitle: 16,
  body: 15,
  small: 13,
  tiny: 11,
};

export const common = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: colors.bg,
  },
  content: {
    padding: spacing.lg,
    paddingBottom: spacing.xxl * 2, // чтобы контент не упирался в нижнюю панель/жест
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: spacing.lg,
  },
  title: {
    color: colors.text,
    fontSize: typography.title,
    fontWeight: '700',
    letterSpacing: 0.5,
  },
  subtitle: {
    color: colors.textMuted,
    fontSize: typography.small,
    marginTop: 2,
  },
  sectionLabel: {
    color: colors.textDim,
    fontSize: typography.tiny,
    fontWeight: '700',
    letterSpacing: 1.5,
    textTransform: 'uppercase',
    marginBottom: spacing.sm,
    marginTop: spacing.lg,
  },
  card: {
    backgroundColor: colors.card,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.borderSoft,
    padding: spacing.lg,
    marginBottom: spacing.md,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  button: {
    backgroundColor: colors.accent,
    borderRadius: radius.md,
    paddingVertical: 14,
    paddingHorizontal: spacing.lg,
    alignItems: 'center',
    justifyContent: 'center',
  },
  buttonPressed: {
    opacity: 0.8,
  },
  buttonText: {
    color: colors.accentDark,
    fontSize: typography.subtitle,
    fontWeight: '700',
    letterSpacing: 0.3,
  },
  buttonSecondary: {
    backgroundColor: colors.accentSoft,
    borderWidth: 1,
    borderColor: colors.border,
  },
  buttonSecondaryText: {
    color: colors.accent,
    fontSize: typography.body,
    fontWeight: '700',
  },
  input: {
    backgroundColor: colors.input,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.borderSoft,
    color: colors.text,
    paddingHorizontal: spacing.md,
    paddingVertical: Platform.OS === 'ios' ? 14 : 11,
    fontSize: typography.body,
  },
  mono: {
    fontFamily: Platform.select({ ios: 'Menlo', android: 'monospace' }),
  },
  pill: {
    paddingHorizontal: spacing.sm + 2,
    paddingVertical: 4,
    borderRadius: radius.pill,
  },
  empty: {
    color: colors.textDim,
    textAlign: 'center',
    fontSize: typography.body,
    paddingVertical: spacing.xxl,
  },
});

export default { colors, spacing, radius, typography, common };
