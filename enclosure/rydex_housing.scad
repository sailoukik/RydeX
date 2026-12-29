// Parametric RydeX 5.0" Housing + 35 mm Sun Hood (ASA 3D Print)
// Target Display: DWIN LI80480C050HA9098 (5.0" 800x480 IPS, ~120.7 x 75.8 mm outline)
// Mount: Rear AMPS 30x38 mm pattern for 22 mm XPulse crossbar clamps

$fn = 48;

// Verify exact physical LCD outline on delivery before final print
lcd_w = 121.5;
lcd_h = 76.6;
lcd_active_w = 109.0;
lcd_active_h = 65.8;

wall = 3.2;
body_d = 28.0;
hood_depth = 35.0;

outer_w = lcd_w + 2 * wall + 12;
outer_h = lcd_h + 2 * wall + 12;

module rounded_box(w, h, d, r=6) {
    linear_extrude(height=d)
        offset(r=r) offset(delta=-r)
            square([w, h], center=true);
}

module main_shell() {
    difference() {
        // Outer ASA body
        rounded_box(outer_w, outer_h, body_d, r=7);
        // Inner electronics cavity (Radxa Zero 3W + carrier PCB + 2000mAh LiPo)
        translate([0, 0, wall])
            rounded_box(outer_w - 2*wall, outer_h - 2*wall, body_d, r=4);
        // AMPS 30x38 mm M4 brass heat-set insert bosses (5.6 mm bore)
        for (x = [-15, 15], y = [-19, 19])
            translate([x, y, -0.1])
                cylinder(h=wall + 1, d=5.6);
    }
}

module sun_hood() {
    translate([0, 0, body_d]) {
        difference() {
            rounded_box(outer_w, outer_h, hood_depth, r=7);
            // Tapered open bottom-front cutout so rider sees full screen
            translate([0, -wall, -0.1])
                rounded_box(outer_w - 2*wall, outer_h - wall, hood_depth + 1, r=4);
            // Angle cut on side visors for cleaner look
            translate([-outer_w, -outer_h/2 - 10, 8])
                rotate([22, 0, 0])
                    cube([outer_w*2, outer_h, hood_depth*2]);
        }
    }
}

// Top GNSS Ceramic Patch Pocket (clear sky view above sun hood)
module gnss_roof_pod() {
    translate([0, outer_h/2 - 13, body_d + hood_depth - 2])
        difference() {
            rounded_box(32, 30, 8, r=4);
            translate([0, 0, 2])
                rounded_box(26, 26, 7, r=2);
        }
}

main_shell();
sun_hood();
gnss_roof_pod();
