import { flat } from './1-flat.js';
import { stairs } from './2-stairs.js';
import { estate } from './3-estate.js';
import { lab } from '../../test/lab.js';

export const chapters = { 1: flat, 2: stairs, 3: estate };
if (DEV) chapters[0] = lab;
