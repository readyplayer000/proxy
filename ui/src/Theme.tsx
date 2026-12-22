export const THEME = {
  colors: {
    bgDark: '#0b0e13',
    panelBg: 'rgba(18, 24, 38, 0.65)',
    panelBorder: 'rgba(56, 189, 248, 0.2)',
    cyan: '#38bdf8',
    cyanGlow: 'rgba(56, 189, 248, 0.4)',
    accentBlue: '#2563eb',
    success: '#10b981',
    warning: '#f59e0b',
    error: '#ef4444',
    textPrimary: '#f8fafc',
    textSecondary: '#94a3b8'
  },
  // Physical properties for Three.js frosted glass panel
  glassMaterial: {
    roughness: 0.15,
    transmission: 0.6,
    thickness: 1.5,
    clearcoat: 1.0,
    clearcoatRoughness: 0.1,
    ior: 1.5, // Index of refraction
    attenuationColor: '#ffffff',
    attenuationDistance: 0.5,
    color: '#1e293b'
  }
};

export default THEME;
