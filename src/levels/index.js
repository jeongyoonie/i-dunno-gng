import { flat } from './1-flat.js';
import { stairs } from './2-stairs.js';
import { lab } from '../../test/lab.js';

export const chapters = { 1: flat, 2: stairs };
if (DEV) chapters[0] = lab;
