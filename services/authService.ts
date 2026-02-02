import { UserRole } from '../types';
import { AUTH_PINS } from '../constants';

export const getAuthRole = (pin: string): UserRole | null => {
  if (pin === AUTH_PINS.ADMIN) return UserRole.ADMIN;
  if (pin === AUTH_PINS.JUDGE) return UserRole.JUDGE;
  if (pin === AUTH_PINS.COACH) return UserRole.COACH;
  return null;
};