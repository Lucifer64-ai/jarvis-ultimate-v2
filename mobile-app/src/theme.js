/**
 * Дизайн-система J.A.R.V.I.S. Mobile — sci-fi HUD / glassmorphism.
 * Глубокий тёмный фон, неоновый циан, оранжевые акценты, стеклянные панели.
 */
import { StyleSheet, Platform } from 'react-native';

export const colors = {
  bg: '#02060c',
  bgDeep: '#010309',
  card: '#071523',
  cardAlt: '#050e19',
  cardPressed: '#0c2234',
  glass: 'rgba(7, 21, 35, 0.82)',
  glassStrong: 'rgba(6, 18, 30, 0.94)',
  border: 'rgba(54, 232, 255, 0.34)',
  borderSoft: 'rgba(84, 170, 210, 0.16)',
  accent: '#36e8ff',
  accentBright: '#c9fbff',
  accentSoft: 'rgba(54, 232, 255, 0.12)',
  accentDark: '#021018',
  orange: '#ffb347',
  orangeSoft: 'rgba(255, 179, 71, 0.14)',
  text: '#ecfaff',
  textMuted: '#8baec4',
  textDim: '#587a90',
  success: '#4dffb8',
  successSoft: 'rgba(77, 255, 184, 0.13)',
  warning: '#ffc857',
  warningSoft: 'rgba(255, 200, 87, 0.13)',
  danger: '#ff5d78',
  dangerSoft: 'rgba(255, 93, 120, 0.14)',
  input: '#04101c',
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
  lg: 18,
  xl: 24,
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
    paddingBottom: spacing.xxl * 2,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: spacing.md,
  },
  title: {
    color: colors.text,
    fontSize: typography.title,
    fontWeight: '800',
    letterSpacing: 1.2,
  },
  subtitle: {
    color: colors.textMuted,
    fontSize: typography.small,
    marginTop: 2,
    letterSpacing: 0.3,
  },
  sectionLabel: {
    color: colors.textDim,
    fontSize: typography.tiny,
    fontWeight: '800',
    letterSpacing: 2,
    textTransform: 'uppercase',
    marginBottom: spacing.sm,
    marginTop: spacing.lg,
  },
  card: {
    backgroundColor: colors.glass,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.borderSoft,
    padding: spacing.lg,
    marginBottom: spacing.md,
  },
  glassCard: {
    backgroundColor: colors.glass,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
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
    fontWeight: '800',
    letterSpacing: 0.8,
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
    letterSpacing: 0.4,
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
