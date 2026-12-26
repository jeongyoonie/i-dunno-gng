import { flat } from './1-flat.js';
import { stairs } from './2-stairs.js';
import { estate } from './3-estate.js';
import { carpark } from './4-carpark.js';
import { lab } from '../../test/lab.js';

export const chapters = { 1: flat, 2: stairs, 3: estate, 4: carpark };
if (DEV) chapters[0] = lab;
