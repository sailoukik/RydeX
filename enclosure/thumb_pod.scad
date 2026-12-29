// RydeX Left-Grip 4-Button Thumb Remote Pod (22 mm Handlebar)
// Print in ASA/PETG with TPU keycaps over IP67 6x6mm tactile switches

$fn = 48;

bar_d = 22.2;
pod_w = 24.0;
pod_h = 56.0;
pod_d = 18.0;

difference() {
    union() {
        // Button housing
        translate([bar_d/2 + 8, 0, 0])
            cube([pod_w, pod_h, pod_d], center=true);
        // 22mm split handlebar clamp collar
        cylinder(h=24, d=bar_d + 8, center=true);
    }
    // 22mm bar bore
    cylinder(h=26, d=bar_d, center=true);
    // Clamp split slot
    translate([-bar_d/2 - 4, 0, 0])
        cube([12, 3, 26], center=true);
    // 4 waterproof tactile button wells (UP, DOWN, ACTION, BACK)
    for (i = [-1.5, -0.5, 0.5, 1.5])
        translate([bar_d/2 + 8, i * 12.5, 2])
            cylinder(h=pod_d, d=8.2, center=true);
}
