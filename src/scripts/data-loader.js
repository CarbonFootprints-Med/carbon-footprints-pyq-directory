const PUBLIC_RECORD_FIELDS = [
    "id",
    "exam",
    "subject",
    "sourceSNo",
    "sourceYear",
    "year",
    "yearLabel",
    "unit",
    "topic",
    "concept",
    "imageBased",
    "marrowId",
    "marrowLink",
];

export const EXPECTED_EXAMS = [
    { id: "neet-pg", name: "NEET PG", recordCount: 147 },
    { id: "ini-cet", name: "INI-CET", recordCount: 298 },
];

const EXPECTED_AIIMS_COUNT = 108;

async function fetchJson(url, description) {
    let response;
    try {
        response = await fetch(url, { headers: { Accept: "application/json" } });
    } catch (error) {
        throw new Error(`Network error loading ${description}: ${error.message}`);
    }

    if (!response.ok) {
        throw new Error(
            `Could not load ${description} (${response.status} ${response.statusText}).`,
        );
    }

    try {
        return await response.json();
    } catch {
        throw new Error(`${description} did not contain valid JSON.`);
    }
}

function validateRegistry(registry) {
    if (!registry || typeof registry !== "object") {
        throw new Error("The subject registry is not a JSON object.");
    }
    if (!Array.isArray(registry.exams) || !Array.isArray(registry.subjects)) {
        throw new Error("The subject registry is missing exams or subjects.");
    }

    const examIds = registry.exams.map((exam) => exam.id).sort();
    const expectedExamIds = EXPECTED_EXAMS.map((exam) => exam.id).sort();
    if (JSON.stringify(examIds) !== JSON.stringify(expectedExamIds)) {
        throw new Error("The subject registry must list NEET PG and INI-CET only.");
    }

    const subject = registry.subjects.find((entry) => entry.id === "microbiology");
    if (!subject || subject.available !== true) {
        throw new Error("Microbiology is missing or unavailable in the subject registry.");
    }
    if (typeof subject.dataPath !== "string" || !subject.dataPath) {
        throw new Error("The Microbiology registry entry has no public data path.");
    }

    return subject;
}

function validateDataset(dataset, exam, subjectId, expectedCount) {
    if (!dataset || typeof dataset !== "object") {
        throw new Error(`${exam} dataset is not a JSON object.`);
    }
    if (dataset.exam !== exam || dataset.subject !== subjectId) {
        throw new Error(`${exam} dataset has an unexpected exam or subject value.`);
    }
    if (!Array.isArray(dataset.records)) {
        throw new Error(`${exam} dataset has no records array.`);
    }
    if (dataset.records.length === 0) {
        throw new Error(`${exam} dataset is empty.`);
    }
    if (dataset.recordCount !== expectedCount || dataset.records.length !== expectedCount) {
        throw new Error(
            `${exam} record count is unexpected (declared ${dataset.recordCount}, ` +
            `loaded ${dataset.records.length}, expected ${expectedCount}).`,
        );
    }

    const ids = new Set();
    for (const [index, record] of dataset.records.entries()) {
        if (!record || typeof record !== "object" || Array.isArray(record)) {
            throw new Error(`${exam} record ${index + 1} is not a JSON object.`);
        }

        const missing = PUBLIC_RECORD_FIELDS.filter(
            (field) => !Object.prototype.hasOwnProperty.call(record, field),
        );
        if (missing.length > 0) {
            throw new Error(
                `${exam} record ${index + 1} is missing fields: ${missing.join(", ")}.`,
            );
        }
        if (Object.prototype.hasOwnProperty.call(record, "reviewLater")) {
            throw new Error(`${exam} public data contains the internal reviewLater field.`);
        }
        if (record.exam !== exam) {
            throw new Error(`${exam} record ${index + 1} has the wrong exam value.`);
        }
        if (typeof record.id !== "string" || !record.id) {
            throw new Error(`${exam} record ${index + 1} has an invalid ID.`);
        }
        if (typeof record.sourceYear !== "string" || !record.sourceYear) {
            throw new Error(`${exam} record ${index + 1} has an invalid source year.`);
        }
        if (typeof record.yearLabel !== "string" || !record.yearLabel) {
            throw new Error(`${exam} record ${index + 1} has an invalid year label.`);
        }
        if (ids.has(record.id)) {
            throw new Error(`${exam} dataset contains duplicate ID ${record.id}.`);
        }
        ids.add(record.id);
    }

    return dataset;
}

function validateAiimsHistory(iniDataset) {
    const aiimsRecords = iniDataset.records.filter(
        (record) => record.sourceYear.toUpperCase().includes("AIIMS"),
    );
    if (aiimsRecords.length !== EXPECTED_AIIMS_COUNT) {
        throw new Error(
            `INI-CET historical AIIMS count is unexpected: expected ` +
            `${EXPECTED_AIIMS_COUNT}, found ${aiimsRecords.length}.`,
        );
    }

    for (const record of aiimsRecords) {
        if (record.yearLabel !== `${record.year} AIIMS`) {
            throw new Error(`Historical AIIMS label is invalid for ${record.id}.`);
        }
    }

    return aiimsRecords;
}

export async function loadMicrobiologyDatasets(registryUrl) {
    const registry = await fetchJson(registryUrl, "subject registry");
    const subject = validateRegistry(registry);
    const dataDirectory = new URL(subject.dataPath, registryUrl);
    const expectedPublicDirectory = new URL(
        `./${subject.id}/`,
        registryUrl,
    );
    if (
        dataDirectory.origin !== registryUrl.origin ||
        dataDirectory.href !== expectedPublicDirectory.href
    ) {
        throw new Error("The Microbiology data path must point to its public subject directory.");
    }

    const results = await Promise.allSettled(
        EXPECTED_EXAMS.map(async (exam) => {
            const url = new URL(`${exam.id}.json`, dataDirectory);
            const rawDataset = await fetchJson(url, `${exam.name} dataset`);
            const dataset = validateDataset(
                rawDataset,
                exam.id,
                subject.id,
                exam.recordCount,
            );
            if (exam.id === "ini-cet") {
                validateAiimsHistory(dataset);
            }
            return dataset;
        }),
    );

    const datasets = {};
    const errors = {};
    for (const [index, result] of results.entries()) {
        const exam = EXPECTED_EXAMS[index];
        if (result.status === "fulfilled") {
            datasets[exam.id] = result.value;
        } else {
            errors[exam.id] = result.reason;
        }
    }

    return { subject, datasets, errors };
}
