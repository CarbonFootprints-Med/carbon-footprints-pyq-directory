
/*
  CARBON FOOTPRINT
  Main JavaScript Entry Point
*/

console.log("Carbon Footprint is running!");

document.addEventListener("DOMContentLoaded", async () => {

    console.log("Website successfully initialised.");

    try {

        // Load the central subject registry
        const response = await fetch("./data/subjects/index.json");

        if (!response.ok) {
            throw new Error("Unable to load subject registry.");
        }

        const registry = await response.json();

        // Display the registered subjects
        console.log("Registered subjects:", registry.subjects);

        console.log(
            "Available subjects:",
            registry.subjects.filter(subject => subject.available)
        );

    } catch (error) {

        console.error("Data loading error:", error);

    }

});
