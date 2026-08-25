const formSection = document.getElementById(
    "monitor-form-section"
);

const monitorForm = document.getElementById(
    "monitor-form"
);

const monitorsContainer = document.getElementById(
    "monitors-container"
);

const dataTypeSelect = document.getElementById(
    "data-type"
);

const operatorSelect = document.getElementById(
    "operator"
);

const expectedValueContainer = document.getElementById(
    "expected-value-container"
);

const expectedValueInput = document.getElementById(
    "expected-value"
);

const formError = document.getElementById(
    "form-error"
);

const formTitle = document.getElementById(
    "form-title"
);

const formSubmitButton = document.getElementById(
    "form-submit-btn"
);


// ID of the monitor currently being edited.
// null means we are creating a new monitor.
let editingMonitorId = null;


const OPERATORS = {

    text: [
        ["equals", "Equals"],
        ["contains", "Contains"],
        ["not_contains", "Does not contain"],
        ["changed", "Changed"],
        ["exists", "Exists"]
    ],

    number: [
        ["less_than", "Less than"],
        ["greater_than", "Greater than"],
        ["less_than_or_equal", "Less than or equal to"],
        ["greater_than_or_equal", "Greater than or equal to"],
        ["equals", "Equals"],
        ["exists", "Exists"]
    ]

};


function updateOperatorOptions(
    selectedOperator = null
) {

    const dataType = dataTypeSelect.value;

    operatorSelect.innerHTML = "";

    for (const [value, label] of OPERATORS[dataType]) {

        const option = document.createElement(
            "option"
        );

        option.value = value;

        option.textContent = label;

        if (value === selectedOperator) {
            option.selected = true;
        }

        operatorSelect.appendChild(option);
    }

    updateExpectedValueVisibility();
}


function updateExpectedValueVisibility() {

    const operator = operatorSelect.value;

    const requiresExpectedValue = ![
        "exists",
        "changed"
    ].includes(operator);

    if (requiresExpectedValue) {

        expectedValueContainer.classList.remove(
            "hidden"
        );

        expectedValueInput.required = true;

    } else {

        expectedValueContainer.classList.add(
            "hidden"
        );

        expectedValueInput.required = false;
    }
}


function showFormError(message) {

    formError.textContent = message;

    formError.classList.remove(
        "hidden"
    );
}


function hideFormError() {

    formError.textContent = "";

    formError.classList.add(
        "hidden"
    );
}


function formatDate(dateString) {

    if (!dateString) {
        return "Never";
    }

    return new Date(
        dateString
    ).toLocaleString();
}


function formatCondition(monitor) {

    const operatorLabels = {

        less_than: "<",

        greater_than: ">",

        less_than_or_equal: "≤",

        greater_than_or_equal: "≥",

        equals: "=",

        contains: "contains",

        not_contains: "does not contain",

        changed: "changes",

        exists: "exists"

    };

    const operator = operatorLabels[
        monitor.operator
    ];


    if (monitor.operator === "exists") {
        return `Element ${operator}`;
    }


    if (monitor.operator === "changed") {
        return "Content changes";
    }


    return `${operator} ${monitor.expected_value}`;
}


async function loadMonitors() {

    monitorsContainer.innerHTML = `
        <div class="loading">
            Loading monitors...
        </div>
    `;

    try {

        const response = await fetch(
            "/monitors"
        );

        if (!response.ok) {

            throw new Error(
                "Failed to load monitors."
            );
        }

        const monitors =
            await response.json();

        renderMonitors(monitors);

    } catch (error) {

        monitorsContainer.innerHTML = `
            <div class="error-message">
                ${escapeHtml(error.message)}
            </div>
        `;
    }
}


function renderMonitors(monitors) {

    if (monitors.length === 0) {

        monitorsContainer.innerHTML = `
            <div class="empty">
                <p>No monitors yet.</p>
                <p>
                    Create your first monitor to get started.
                </p>
            </div>
        `;

        return;
    }


    monitorsContainer.innerHTML = "";


    for (const monitor of monitors) {

        const card = document.createElement(
            "div"
        );

        card.className = "monitor-card";


        const statusClass = monitor.active
            ? ""
            : "paused";


        const statusText = monitor.active
            ? "Active"
            : "Paused";


        const lastValue =
            monitor.last_value === null
                ? "Not checked yet"
                : monitor.last_value;


        card.innerHTML = `

            <div class="monitor-header">

                <div>

                    <h3>
                        ${escapeHtml(
                            getTitle(monitor)
                        )}
                    </h3>

                    <div class="monitor-url">
                        ${escapeHtml(
                            monitor.url
                        )}
                    </div>

                </div>


                <div class="status ${statusClass}">
                    <span class="status-dot"></span>
                    ${statusText}
                </div>

            </div>


            <div class="monitor-condition">
                ${escapeHtml(
                    formatCondition(monitor)
                )}
            </div>


            <div class="monitor-value">
                <strong>Current:</strong>
                ${escapeHtml(
                    String(lastValue)
                )}
            </div>


            <div class="monitor-meta">
                Every ${monitor.interval_minutes} minute(s)
                ·
                Last checked:
                ${formatDate(
                    monitor.last_checked_at
                )}
            </div>


            <div class="monitor-actions">

                <button
                    class="secondary-btn run-btn"
                    data-id="${monitor.id}"
                >
                    Run Now
                </button>


                <button
                    class="secondary-btn edit-btn"
                    data-id="${monitor.id}"
                >
                    Edit
                </button>


                <button
                    class="secondary-btn toggle-btn"
                    data-id="${monitor.id}"
                    data-active="${monitor.active}"
                >
                    ${monitor.active
                        ? "Pause"
                        : "Resume"}
                </button>


                <button
                    class="danger-btn delete-btn"
                    data-id="${monitor.id}"
                >
                    Delete
                </button>

            </div>
        `;


        monitorsContainer.appendChild(card);
    }


    attachMonitorActions();
}


function getTitle(monitor) {

    if (monitor.last_value) {

        const value = String(
            monitor.last_value
        );

        if (value.length <= 50) {
            return value;
        }
    }

    return `Monitor #${monitor.id}`;
}


function escapeHtml(value) {

    return value
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}


function attachMonitorActions() {

    document.querySelectorAll(
        ".run-btn"
    ).forEach(button => {

        button.addEventListener(
            "click",
            () => runMonitor(
                button.dataset.id
            )
        );
    });


    document.querySelectorAll(
        ".edit-btn"
    ).forEach(button => {

        button.addEventListener(
            "click",
            () => startEditingMonitor(
                button.dataset.id
            )
        );
    });


    document.querySelectorAll(
        ".toggle-btn"
    ).forEach(button => {

        button.addEventListener(
            "click",
            () => toggleMonitor(
                button.dataset.id,
                button.dataset.active === "true"
            )
        );
    });


    document.querySelectorAll(
        ".delete-btn"
    ).forEach(button => {

        button.addEventListener(
            "click",
            () => deleteMonitor(
                button.dataset.id
            )
        );
    });
}


async function startEditingMonitor(id) {

    try {

        const response = await fetch(
            `/monitors/${id}`
        );


        if (!response.ok) {

            throw new Error(
                "Failed to load monitor."
            );
        }


        const monitor =
            await response.json();


        editingMonitorId = monitor.id;


        formTitle.textContent =
            "Edit Monitor";


        formSubmitButton.textContent =
            "Save Changes";


        document.getElementById(
            "url"
        ).value = monitor.url;


        document.getElementById(
            "selector"
        ).value = monitor.selector;


        dataTypeSelect.value =
            monitor.data_type;


        updateOperatorOptions(
            monitor.operator
        );


        if (monitor.expected_value !== null) {

            expectedValueInput.value =
                monitor.expected_value;

        } else {

            expectedValueInput.value = "";
        }


        document.getElementById(
            "interval"
        ).value =
            monitor.interval_minutes;


        document.getElementById(
            "email"
        ).value =
            monitor.email;


        hideFormError();


        formSection.classList.remove(
            "hidden"
        );


        formSection.scrollIntoView({
            behavior: "smooth"
        });

    } catch (error) {

        alert(error.message);
    }
}


function resetForm() {

    editingMonitorId = null;

    monitorForm.reset();


    formTitle.textContent =
        "New Monitor";


    formSubmitButton.textContent =
        "Create Monitor";


    updateOperatorOptions();

    hideFormError();
}


async function runMonitor(id) {

    try {

        const response = await fetch(
            `/monitors/${id}/run`,
            {
                method: "POST"
            }
        );


        if (!response.ok) {

            throw new Error(
                "Monitor execution failed."
            );
        }


        await loadMonitors();

    } catch (error) {

        alert(error.message);
    }
}


async function toggleMonitor(
    id,
    currentlyActive
) {

    try {

        const response = await fetch(
            `/monitors/${id}`,
            {
                method: "PATCH",

                headers: {
                    "Content-Type":
                        "application/json"
                },

                body: JSON.stringify({
                    active:
                        !currentlyActive
                })
            }
        );


        if (!response.ok) {

            const data =
                await response.json();

            throw new Error(
                data.detail ||
                "Failed to update monitor."
            );
        }


        await loadMonitors();

    } catch (error) {

        alert(error.message);
    }
}


async function deleteMonitor(id) {

    const confirmed = confirm(
        "Delete this monitor?"
    );


    if (!confirmed) {
        return;
    }


    try {

        const response = await fetch(
            `/monitors/${id}`,
            {
                method: "DELETE"
            }
        );


        if (!response.ok) {

            throw new Error(
                "Failed to delete monitor."
            );
        }


        await loadMonitors();

    } catch (error) {

        alert(error.message);
    }
}


monitorForm.addEventListener(
    "submit",
    async event => {

        event.preventDefault();

        hideFormError();


        const dataType =
            dataTypeSelect.value;


        const operator =
            operatorSelect.value;


        const expectedValue =
            ["exists", "changed"].includes(
                operator
            )
                ? null
                : expectedValueInput.value;


        const payload = {

            url:
                document.getElementById(
                    "url"
                ).value,

            selector:
                document.getElementById(
                    "selector"
                ).value,

            data_type:
                dataType,

            operator:
                operator,

            expected_value:
                expectedValue,

            interval_minutes:
                Number(
                    document.getElementById(
                        "interval"
                    ).value
                ),

            email:
                document.getElementById(
                    "email"
                ).value
        };


        try {

            let response;


            if (editingMonitorId === null) {

                // CREATE

                response = await fetch(
                    "/monitors",
                    {
                        method: "POST",

                        headers: {
                            "Content-Type":
                                "application/json"
                        },

                        body:
                            JSON.stringify(
                                payload
                            )
                    }
                );

            } else {

                // UPDATE

                response = await fetch(
                    `/monitors/${editingMonitorId}`,
                    {
                        method: "PATCH",

                        headers: {
                            "Content-Type":
                                "application/json"
                        },

                        body:
                            JSON.stringify(
                                payload
                            )
                    }
                );
            }


            const data =
                await response.json();


            if (!response.ok) {

                throw new Error(
                    data.detail ||
                    "Failed to save monitor."
                );
            }


            resetForm();


            formSection.classList.add(
                "hidden"
            );


            await loadMonitors();

        } catch (error) {

            showFormError(
                error.message
            );
        }
    }
);


dataTypeSelect.addEventListener(
    "change",
    () => updateOperatorOptions()
);


operatorSelect.addEventListener(
    "change",
    updateExpectedValueVisibility
);


document.getElementById(
    "new-monitor-btn"
).addEventListener(
    "click",
    () => {

        resetForm();

        formSection.classList.remove(
            "hidden"
        );
    }
);


document.getElementById(
    "cancel-btn"
).addEventListener(
    "click",
    () => {

        resetForm();

        formSection.classList.add(
            "hidden"
        );
    }
);


document.getElementById(
    "refresh-btn"
).addEventListener(
    "click",
    loadMonitors
);


// Initialize page.
updateOperatorOptions();

loadMonitors();