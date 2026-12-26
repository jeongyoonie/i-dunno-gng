import { flat } from './1-flat.js';
import { lab } from '../../test/lab.js';

export const chapters = { 1: flat };
if (DEV) chapters[0] = lab;
