"""Band widths and scaled reconstruction values adapted from FFmpeg n7.1 libavcodec/nellymoser.c.
/*
 * Common code between Nellymoser encoder and decoder
 * Copyright (c) 2007 a840bda5870ba11f19698ff6eb9581dfb0f95fa5,
 *                    539459aeb7d425140b62a3ec7dbf6dc8e408a306, and
 *                    520e17cd55896441042b14df2566a6eb610ed444
 * Copyright (c) 2007 Loic Minier <lool at dooz.org>
 *                    Benjamin Larsson
 *
 * Permission is hereby granted, free of charge, to any person obtaining a
 * copy of this software and associated documentation files (the "Software"),
 * to deal in the Software without restriction, including without limitation
 * the rights to use, copy, modify, merge, publish, distribute, sublicense,
 * and/or sell copies of the Software, and to permit persons to whom the
 * Software is furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in
 * all copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL
 * THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
 * FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
 * DEALINGS IN THE SOFTWARE.
 */
"""
LENGTHS=[2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 4, 4, 5, 6, 6, 7, 8, 9, 10, 12, 14, 15]
QUANT=[0, -6941, 5918, -12491, -3712, 3075, 12057, -16239, -9773, -4775, -568, 3203, 7429, 12176, 18199, -19569, -14801, -11555, -8826, -6550, -4553, -2731, -1085, 465, 2088, 3910, 6051, 8555, 11431, 14826, 19594, -19574, -16290, -14348, -12815, -11405, -9965, -8577, -7295, -6263, -5288, -4308, -3326, -2482, -1718, -1016, -393, 211, 820, 1423, 2118, 2886, 3744, 4725, 5737, 6902, 8269, 9684, 11088, 12551, 14199, 16157, 19643, -21100, -16854, -15552, -14523, -13650, -12896, -12283, -11728, -11184, -10650, -10061, -9493, -8947, -8303, -7539, -6789, -6042, -5282, -4580, -3979, -3367, -2834, -2336, -1918, -1532, -1182, -907, -606, -300, -60, 167, 392, 616, 804, 1000, 1195, 1388, 1614, 1845, 2095, 2351, 2619, 2888, 3186, 3551, 3907, 4264, 4624, 5015, 5477, 6014, 6580, 7196, 7837, 8517, 9252, 10003, 10715, 11489, 12335, 13294, 14520, 15918, 18763]
