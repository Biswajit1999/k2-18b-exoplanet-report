"use strict";

async function loadMiriBandExplorer() {
  const response = await fetch("results/miri_band_sensitivity/designs.csv");
  if (!response.ok) {
    return;
  }
  const [header, ...rows] = (await response.text()).trim().split(/\r?\n/);
  const columns = header.split(",");
  // These generated rows have scalar fields with no embedded commas.
  const scenarios = rows.map(row =>
    Object.fromEntries(row.split(",").map((value, index) => [columns[index], value]))
  ).filter(row =>
    row.drop_5p375 === "False" && row.baseline === "linear" &&
    Number(row.blue_shift_um) === 0 && Number(row.red_shift_um) === 0
  );
  if (scenarios.length !== 9) {
    return;
  }
  const rho = document.getElementById("miri-rho");
  const floor = document.getElementById("miri-floor");
  const result = document.getElementById("miri-result");
  const fixed = (value, digits) => Number(value).toFixed(digits);
  function update() {
    const row = scenarios.find(item =>
      Number(item.rho_adjacent) === Number(rho.value) &&
      Number(item.white_floor_ppm) === Number(floor.value)
    );
    if (!row) {
      result.textContent = "No matching scenario.";
      return;
    }
    result.textContent =
      "Nominal bands, linear continuum. Shorter band " +
      fixed(row.blue_amplitude_ppm, 1) + " ± " + fixed(row.blue_1se_ppm, 1) +
      " ppm. Longer band " + fixed(row.red_amplitude_ppm, 1) + " ± " +
      fixed(row.red_1se_ppm, 1) + " ppm. Conditional p = " +
      Number(row.joint_p).toPrecision(3) + ". Idealised 80% power at " +
      fixed(row.power80_both_ppm, 0) + " ppm per band.";
  }
  rho.addEventListener("change", update);
  floor.addEventListener("change", update);
  update();
  document.getElementById("miri-controls").hidden = false;
}

loadMiriBandExplorer().catch(() => {
  // Keep the static figure and evidence downloads available if loading fails.
});
