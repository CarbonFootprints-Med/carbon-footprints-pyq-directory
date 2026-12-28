import {
    loadMicrobiologyDatasets,
    EXPECTED_EXAMS,
} from "./data-loader.js";

const elements = {
    subjectStatus: document.querySelector("#subject-status"),
    registryMessage: document.querySelector("#registry-message"),
    aiimsNote: document.querySelector("#aiims-note"),
    aiimsMessage: document.querySelector("#aiims-message"),
};

function setStatus(element, state, message) {
    element.dataset.state = state;
    element.textContent = message;
}

function setDatasetStatus(exam, state, statusMessage, detailMessage, count = "—") {
    const status = document.querySelector(`[data-dataset-status="${exam}"]`);
    const detail = document.querySelector(`[data-dataset-message="${exam}"]`);
    const recordCount = document.querySelector(`[data-record-count="${exam}"]`);

    setStatus(status, state, statusMessage);
    detail.textContent = detailMessage;
    recordCount.textContent = count;
}

async function start() {
    setStatus(elements.subjectStatus, "loading", "Checking registry");
    elements.registryMessage.textContent = "Loading the subject registry…";

    try {
        const result = await loadMicrobiologyDatasets(
            new URL("./data/subjects/index.json", document.baseURI),
        );

        setStatus(elements.subjectStatus, "success", "Available");
        elements.registryMessage.textContent =
            `${result.subject.name} is available in the subject registry.`;

        for (const exam of EXPECTED_EXAMS) {
            const dataset = result.datasets[exam.id];
            if (!dataset) {
                const error = result.errors[exam.id];
                setDatasetStatus(
                    exam.id,
                    "error",
                    "Not loaded",
                    error?.message ?? "The public dataset could not be loaded.",
                );
                continue;
            }
            setDatasetStatus(
                exam.id,
                "success",
                "Loaded",
                `Public dataset loaded · ${dataset.records.length} records available to the frontend`,
                dataset.records.length.toLocaleString(),
            );
        }

        const iniDataset = result.datasets["ini-cet"];
        if (iniDataset) {
            const aiimsRecords = iniDataset.records.filter(
                (record) => record.sourceYear.toUpperCase().includes("AIIMS"),
            );
            const years = [...new Set(aiimsRecords.map((record) => record.yearLabel))]
                .sort((left, right) => Number.parseInt(left, 10) - Number.parseInt(right, 10));

            elements.aiimsNote.dataset.state = "success";
            elements.aiimsMessage.textContent =
                `${aiimsRecords.length} historical records recognized. Labels retained: ${years.join(", ")}.`;
        } else {
            elements.aiimsNote.dataset.state = "error";
            elements.aiimsMessage.textContent = result.errors["ini-cet"].message;
        }
    } catch (error) {
        console.error("Microbiology data loading failed:", error);
        setStatus(elements.subjectStatus, "error", "Unavailable");
        elements.registryMessage.textContent = error.message;
        elements.aiimsNote.dataset.state = "error";
        elements.aiimsMessage.textContent =
            "Historical year labels could not be checked until the INI-CET dataset loads.";

        for (const exam of EXPECTED_EXAMS) {
            setDatasetStatus(
                exam.id,
                "error",
                "Not loaded",
                "Check the subject registry and public data files.",
            );
        }
    }
}

document.addEventListener("DOMContentLoaded", start, { once: true });
