// RydeX 5.0" housing for the 100 x 80 mm carrier board (ASA). Sizes in mm.
//
// Three prints:  front (bezel + sun hood), retainer (holds the screen and board), rear (shell with the mount)
//   openscad -D 'part="rear"' -o rear.stl rydex_housing.scad
// Collision check: tools/check_fit.sh. Assembly order: README.md
//
// x: right as the rider sees it, y: up, z: towards the rider, z = 0 is the back of the shell.

part = "assembly";  // assembly, exploded, front, retainer, rear, stand_*, or clash_* (see the end)
$fn = 40;

// Screen (DWIN LI80480C050HA9098). Measure the real one before the final print.
lcd = [120.7, 75.8, 3];
lcd_gap = 0.4;
view = [109, 65.8];         // 108 x 64.8 visible, 0.5 spare each side
view_up = 2.19;             // the visible area sits above the panel's middle

wall = 3.2;
cavity = [142, 88.6];
depth = 29.5;               // inside, from the back wall to the front of the screen
lip = 2.5;                  // bezel over the screen's edge
foam = 0.8;                 // gasket between screen and bezel
hood_top = 35;
hood_bottom = 6;
flange = 2.6;               // extra width at the joint, for the 2 mm seal cord

// Stack, from the back wall
joint = wall + depth;
lcd_back = joint - lcd[2];
plate = 1.5;
board_gap = 4;              // the folded screen cable lives here
board_front = lcd_back - board_gap;
board_back = board_front - 1.6;
radxa_front = board_back - 11;
radxa_back = radxa_front - 1.6;

shell = [cavity[0] + 2 * wall, cavity[1] + 2 * wall];
rim = [shell[0] + 2 * flange, shell[1] + 2 * flange];

// Board position (board_plan.py: mm from the top left corner, seen from the back)
function bx(x) = 35.25 - x;
function by(y) = 36.7 - y;
posts = [[96.5, 3.5], [96.5, 76.5], [32, 3.5], [3.5, 18.5], [3.5, 76.5]];  // H5 H6 H7 H1 H3
corners = [for (x = [-69, 69], y = [-40.8, 40.8]) [x, y]];
clamps = [for (x = [-65.5, 65.5], y = [-14, 14]) [x, y]];
battery = [34, 50, 10.5];
battery_at = [bx(-17.6), by(45)];

module plan(size, r, h) {
    linear_extrude(height = h) offset(r = r) offset(delta = -r) square(size, center = true);
}
module at(points, z = 0) { for (p = points) translate([p[0], p[1], z]) children(); }
// A shape on a side wall, its own z pointing outwards
module bottom_wall(x, z) { translate([x, -cavity[1] / 2, z]) rotate([90, 0, 0]) children(); }
module left_wall(y, z) { translate([-cavity[0] / 2, y, z]) rotate([0, -90, 0]) children(); }

module rear() {
    gps = [26.2, 26.2, 9];
    difference() {
        union() {
            plan(shell, 7, joint);
            // flange for the seal, sloped underneath so it prints without support
            hull() {
                translate([0, 0, joint - 4]) plan(rim, 8, 4);
                translate([0, 0, joint - 4 - flange]) plan(shell, 7, 0.1);
            }
            translate([0, 0, -2.5]) plan([44, 50], 6, 3);                 // mounting pad
            translate([0, cavity[1] / 2 + (gps[2] + 2) / 2, joint / 2])   // GPS antenna box on the roof
                cube([gps[0] + 5, gps[2] + 2, joint], center = true);
        }
        difference() {
            translate([0, 0, wall]) plan(cavity, 4, joint);
            at(corners, wall - 1) cylinder(d = 7, h = board_front - wall);
        }
        translate([-gps[0] / 2, cavity[1] / 2 - 1, wall]) cube([gps[0], gps[2] + 1, gps[1]]);
        at(corners, -5) cylinder(d = 3.4, h = 60);                        // M3 case screws
        for (x = [-15, 15], y = [-19, 19])                                // AMPS, M4 inserts, closed inside
            translate([x, y, -2.6]) cylinder(d = 5.6, h = 5);
        translate([0, 0, joint - 1.5]) linear_extrude(2) difference() {   // groove for the 2 mm cord
            offset(r = 8) offset(delta = -8) square([shell[0] + 1.6, shell[1] + 1.6], center = true);
            offset(r = 6) offset(delta = -6) square([shell[0] - 2.8, shell[1] - 2.8], center = true);
        }
        translate([bx(41), by(2.3), -1]) cylinder(d = 10, h = 9);         // light sensor window
        translate([bx(41), by(2.3), -1]) cylinder(d = 14, h = 2.5);       // clear 1.5 mm disc, glued in
        bottom_wall(bx(51), board_back - 1.6) linear_extrude(20, center = true)  // USB-C plug
            offset(r = 2) square([10, 5], center = true);
        bottom_wall(bx(74.7), 11.5) cylinder(d = 12.2, h = 20, center = true);     // power button
        bottom_wall(bx(-17), 13) cylinder(d = 4, h = 20, center = true);         // breather
        bottom_wall(bx(-17), 13) translate([0, 0, -1]) cylinder(d = 13, h = 2);  // its membrane, inside
        for (y = [45, 64]) left_wall(by(y), 12.8) cylinder(d = 12.7, h = 20, center = true);  // PG7 glands
    }
}

module front() {
    bezel = joint + foam;
    difference() {
        union() {
            translate([0, 0, joint]) plan(rim, 8, foam + lip);
            difference() {                                                // hood, open at the bottom
                translate([0, 0, joint + 1]) plan(rim, 8, foam + lip - 1 + hood_top);
                translate([0, -wall - 10, bezel + lip])
                    plan([rim[0] - 2 * wall, rim[1] - wall + 17.5], 5, hood_top + 1);
                translate([-rim[0], 0, 0]) rotate([90, 0, 90]) linear_extrude(2 * rim[0])
                    polygon([[rim[1] / 2, bezel + lip + hood_top], [-rim[1] / 2, bezel + lip + hood_bottom],
                             [-rim[1] / 2 - 1, 200], [rim[1] / 2 + 1, 200]]);
            }
            intersection() {
                translate([0, 0, board_front]) plan([cavity[0] - 0.4, cavity[1] - 0.4], 3.8, joint);
                union() {
                    at(corners, board_front + 0.2) cylinder(d = 7, h = joint - board_front);
                    at(clamps, lcd_back) cylinder(d = 7, h = joint - lcd_back + 0.1);
                }
            }
        }
        translate([0, view_up, joint - 1]) plan(view, 1, 20);
        translate([0, 0, joint - 1]) plan([lcd[0] + 2 * lcd_gap, lcd[1] + 2 * lcd_gap], 0.5, 1 + foam);
        at(corners, board_front) cylinder(d = 4.2, h = 7);                // M3 inserts
        at(clamps, lcd_back - 0.1) cylinder(d = 3.6, h = 5);              // M2.5 inserts
    }
}

module retainer() {
    difference() {
        union() {
            translate([0, 0, lcd_back - plate]) difference() {
                plan([cavity[0] - 1.5, cavity[1] - 1.5], 4, plate);
                translate([0, 0, -1]) {
                    at(corners) cylinder(d = 8.4, h = 9);
                    translate([bx(71.5), -60, 0]) cube([bx(20) - bx(71.5), 60 + by(40), 9]);  // screen cable
                    translate([bx(90), by(36), 0]) cube([68, 30, 9]);                         // lighter
                }
            }
            at([for (p = posts) [bx(p[0]), by(p[1])]], board_front) cylinder(d = 6, h = board_gap);
            // battery end stops, the strap goes through the slots beside them
            for (s = [-1, 1]) translate([battery_at[0], battery_at[1] + s * (battery[1] / 2 + 1.5), lcd_back - plate - 2.4])
                cube([battery[0] - 4, 2, 5], center = true);
        }
        for (x = [-1, 1]) translate([battery_at[0] + x * (battery[0] / 2 - 2), battery_at[1], lcd_back])
            cube([2.5, 14, 9], center = true);
        at([for (p = posts) [bx(p[0]), by(p[1])]], board_front - 1) cylinder(d = 3.6, h = 9);  // M2.5 inserts
        at(clamps, 0) cylinder(d = 2.8, h = 60);
    }
}

// Stand-ins for the parts inside, from the real board positions
module part_box(x1, y1, x2, y2, z1, z2) { translate([bx(x2), by(y2), z1]) cube([x2 - x1, y2 - y1, z2 - z1]); }
module screen() { translate([-lcd[0] / 2, -lcd[1] / 2, lcd_back + 0.01]) cube(lcd); }
module board() {
    difference() {
        part_box(0, 0, 100, 80, board_back, board_front - 0.01);
        part_box(47.8, 41.5, 70.8, 46.5, 0, 90);
        at([for (p = posts) [bx(p[0]), by(p[1])]]) cylinder(d = 2.7, h = 90);
    }
    // x1, y1, x2, y2, height on the board's back
    for (b = [[-0.85, 3.1, 7, 10.8, 3.3], [46, 71.9, 56, 80.25, 3.3],                    // J7, J2
              [32, 73, 43, 80, 15], [58, 73, 66.5, 80, 15], [83, 73, 91.5, 80, 15],      // J3 J4 J1 with plugs and wires
              [68, -6, 79, 6.6, 5], [80, -6, 87, 6.6, 5],                                // J5 J6 with plugs
              [91, 52, 99, 62, 8], [69, 52, 78, 59.5, 3.2], [50, 49.5, 60, 54.5, 3],     // C1 L1 C14
              [92, 62.5, 98.5, 72.5, 2.8], [67, 73.8, 83, 79.6, 1.7], [83, 25, 100, 39, 2.6], // D1, buttons, ESP32
              [47, 31, 72, 37.5, 2.2], [81, 12, 86, 17, 3]])                             // J8, J10 with plug
        part_box(b[0], b[1], b[2], b[3], board_back - b[4], board_back + 0.01);
    at([for (p = [[3.5, 18.5], [26.5, 18.5], [3.5, 76.5], [26.5, 76.5]]) [bx(p[0]), by(p[1])]], radxa_front + 0.01)
        cylinder(d = 5, h = 11);
}
module radxa() {
    part_box(0, 15, 30, 80, radxa_back, radxa_front);
    part_box(1, 16, 29, 79, radxa_back - 3.5, radxa_back + 0.01);
}
module loose() {
    translate([battery_at[0], battery_at[1], lcd_back - plate - battery[2] / 2 - 0.01]) cube(battery, center = true);
    part_box(-20, 22, -0.01, 33, radxa_back - 5.5, radxa_back + 2);    // HDMI plug at the Radxa
    part_box(-20, 1.5, -0.9, 12.5, board_back - 5.5, board_back + 2);  // HDMI plug at J7
    bottom_wall(bx(74.7), 11.5) translate([0, 0, -20]) cylinder(d = 12, h = 20);        // power button body
    bottom_wall(bx(74.7), 11.5) translate([0, 0, -3]) cylinder(d = 16, h = 2.9);        // and nut
    for (y = [45, 64]) left_wall(by(y), 12.8) translate([0, 0, -5.5]) cylinder(d = 19, h = 5.4);  // gland nuts
    translate([0, cavity[1] / 2 + 4, wall + 13.1]) cube([25, 8, 25], center = true);  // GPS antenna
}
module cable() {  // folded screen cable: wide part with its components, then the 20.5 mm tail up to the slot
    part_box(21.6, 48, 69.6, 74.6, lcd_back - 1.9, lcd_back - 0.05);
    part_box(49, 44, 69.6, 48, lcd_back - 1.9, lcd_back - 0.05);
}

if (part == "front") front();
if (part == "retainer") retainer();
if (part == "rear") rear();
if (part == "assembly" || part == "exploded") {
    gap = part == "exploded" ? 45 : 0;
    color("#55585c") rear();
    translate([0, 0, gap]) { color("green") board(); color("mediumpurple") radxa(); color("orange") loose(); }
    translate([0, 0, 2 * gap]) color("tan") retainer();
    translate([0, 0, 3 * gap]) { color("#222") screen(); color("#c68a2a") cable(); }
    translate([0, 0, 4 * gap]) color("#8d9196") front();
}
if (part == "stand_board") board();
if (part == "stand_radxa") radxa();
if (part == "stand_loose") loose();
if (part == "stand_screen") screen();
if (part == "stand_cable") cable();
// Overlaps between things that must not touch: each of these has to come out empty
if (part == "clash_rear") intersection() { rear(); union() { board(); radxa(); loose(); screen(); } }
if (part == "clash_front") intersection() { front(); union() { board(); radxa(); loose(); screen(); cable(); } }
if (part == "clash_retainer") intersection() { retainer(); union() { board(); radxa(); loose(); screen(); cable(); } }
if (part == "clash_case") intersection() { rear(); union() { translate([0, 0, 0.02]) front(); retainer(); } }
if (part == "clash_held") intersection() { translate([0, 0, 0.02]) front(); retainer(); }
if (part == "clash_loose") intersection() { loose(); union() { board(); radxa(); screen(); } }
if (part == "clash_cable") intersection() { cable(); union() { board(); radxa(); loose(); } }
if (part == "clash_proof") intersection() { rear(); translate([0, 0, -8]) radxa(); }  // must NOT be empty
