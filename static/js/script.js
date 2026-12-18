document.addEventListener("DOMContentLoaded", function () {
    const form = document.getElementById("processForm");
    const button = document.getElementById("processButton");
    const videoInput = document.getElementById("video");
    const selectedFile = document.getElementById("selectedFile");

    const pipelineStatus = document.getElementById("pipelineStatus");
    const progressBar = document.getElementById("overallProgressBar");
    const progressText = document.getElementById("overallProgressText");
    const errorMessage = document.getElementById("errorMessage");
    const resultContainer = document.getElementById("resultLinkContainer");
    const resultLink = document.getElementById("resultLink");

    const stageOrder = [
        "transcription",
        "translation",
        "emotion",
        "speech",
        "lip_sync",
        "final_video"
    ];

    let pollingJobId = null;
    let polling = false;

    // Display the selected video filename.
    if (videoInput) {
        videoInput.addEventListener("change", function () {
            if (this.files && this.files.length > 0 && selectedFile) {
                selectedFile.textContent =
                    "Selected: " + this.files[0].name;
            }
        });
    }

    function showError(message) {
        if (errorMessage) {
            errorMessage.textContent =
                message || "Something went wrong during processing.";
            errorMessage.hidden = false;
        }

        if (pipelineStatus) {
            pipelineStatus.textContent = "Processing failed.";
        }
    }

    function setButtonState(disabled, text) {
        if (button) {
            button.disabled = disabled;
            button.textContent = text;
        }
    }

    function updateStage(stageKey, status, message) {
        const stage = document.querySelector(
            '[data-stage-key="' + stageKey + '"]'
        );

        if (!stage) {
            return;
        }

        stage.classList.remove(
            "stage-active",
            "stage-completed",
            "stage-failed",
            "processing-active"
        );

        const statusText = stage.querySelector(".stage-status");
        const indicator = stage.querySelector(".stage-indicator");

        if (status === "in_progress") {
            stage.classList.add("stage-active");

            if (statusText) {
                statusText.textContent = message || "In progress...";
            }
        } else if (status === "completed") {
            stage.classList.add("stage-completed");

            if (statusText) {
                statusText.textContent = message || "Completed";
            }

            if (indicator) {
                indicator.textContent = "✓";
            }
        } else if (status === "failed") {
            stage.classList.add("stage-failed");

            if (statusText) {
                statusText.textContent = message || "Failed";
            }
        } else {
            if (statusText) {
                statusText.textContent = message || "Waiting";
            }
        }
    }

    function resetStages() {
        document.querySelectorAll(".pipeline-step").forEach(function (stage) {
            stage.classList.remove(
                "stage-active",
                "stage-completed",
                "stage-failed",
                "processing-active"
            );

            const statusText = stage.querySelector(".stage-status");
            const indicator = stage.querySelector(".stage-indicator");

            if (statusText) {
                statusText.textContent = "Waiting";
            }

            if (indicator) {
                const index = stageOrder.indexOf(
                    stage.getAttribute("data-stage-key")
                );

                indicator.textContent = index >= 0
                    ? String(index + 1)
                    : "";
            }
        });

        if (progressBar) {
            progressBar.style.width = "0%";
        }

        if (progressText) {
            progressText.textContent = "0% completed";
        }

        if (resultContainer) {
            resultContainer.hidden = true;
        }

        if (errorMessage) {
            errorMessage.hidden = true;
        }
    }

    function calculateProgress() {
        let completedCount = 0;

        stageOrder.forEach(function (stageKey) {
            const stage = document.querySelector(
                '[data-stage-key="' + stageKey + '"]'
            );

            if (
                stage &&
                stage.classList.contains("stage-completed")
            ) {
                completedCount++;
            }
        });

        return Math.round(
            (completedCount / stageOrder.length) * 100
        );
    }

    function updateProgress(data) {
        // Flask returns one current stage at a time.
        if (data.stage_key) {
            updateStage(
                data.stage_key,
                data.stage_status || "waiting",
                data.message || ""
            );
        }

        // A completed job means the entire pipeline has finished.
        if (data.status === "Completed" ||
            data.status === "completed") {

            stageOrder.forEach(function (stageKey) {
                updateStage(stageKey, "completed");
            });

            if (progressBar) {
                progressBar.style.width = "100%";
            }

            if (progressText) {
                progressText.textContent = "100% completed";
            }

            if (pipelineStatus) {
                pipelineStatus.textContent =
                    "Dubbing completed successfully!";
            }

            if (resultContainer && resultLink && data.result_url) {
                resultLink.href = data.result_url;
                resultContainer.hidden = false;
            }

            setButtonState(false, "Start Video Dubbing");

            return true;
        }

        if (data.status === "Failed" ||
            data.status === "failed") {

            if (data.stage_key) {
                updateStage(
                    data.stage_key,
                    "failed",
                    data.message || "Processing failed."
                );
            }

            showError(
                data.error ||
                data.message ||
                "Processing failed. Check the Flask terminal for details."
            );

            setButtonState(false, "Try Again");

            return true;
        }

        // Estimate overall progress using completed stages.
        // The current stage's internal completion percentage is unknown.
        let percentage = calculateProgress();

        if (data.stage_key && data.stage_status === "in_progress") {
            const currentIndex = stageOrder.indexOf(data.stage_key);

            if (currentIndex >= 0) {
                percentage = Math.max(
                    percentage,
                    Math.round(
                        (currentIndex / stageOrder.length) * 100
                    )
                );
            }
        }

        if (progressBar) {
            progressBar.style.width = percentage + "%";
        }

        if (progressText) {
            progressText.textContent = percentage + "% completed";
        }

        if (pipelineStatus && data.message) {
            pipelineStatus.textContent = data.message;
        }

        return false;
    }

    async function pollProgress(jobId) {
        if (polling) {
            return;
        }

        polling = true;
        pollingJobId = String(jobId);

        try {
            while (pollingJobId === String(jobId)) {
                const response = await fetch(
                    "/progress/" + encodeURIComponent(jobId),
                    {
                        method: "GET",
                        cache: "no-store",
                        headers: {
                            "Accept": "application/json"
                        }
                    }
                );

                const data = await response.json();

                if (!response.ok) {
                    throw new Error(
                        data.error ||
                        data.message ||
                        "Unable to retrieve pipeline progress."
                    );
                }

                const finished = updateProgress(data);

                if (finished) {
                    pollingJobId = null;
                    break;
                }

                // This delay controls request frequency only.
                // Progress changes only when Flask reports a new state.
                await new Promise(function (resolve) {
                    window.setTimeout(resolve, 1000);
                });
            }
        } catch (error) {
            showError(error.message);
            setButtonState(false, "Try Again");
            pollingJobId = null;
        } finally {
            polling = false;
        }
    }

    if (form) {
        form.addEventListener("submit", async function (event) {
            event.preventDefault();

            if (!videoInput ||
                !videoInput.files ||
                videoInput.files.length === 0) {
                showError("Please select a video first.");
                return;
            }

            if (polling) {
                showError("A video is already being monitored.");
                return;
            }

            resetStages();

            if (pipelineStatus) {
                pipelineStatus.textContent =
                    "Uploading video and starting the AI pipeline...";
            }

            setButtonState(true, "Starting...");

            try {
                const response = await fetch(form.action, {
                    method: "POST",
                    body: new FormData(form),
                    headers: {
                        "Accept": "application/json"
                    }
                });

                const data = await response.json();

                if (!response.ok) {
                    throw new Error(
                        data.message ||
                        data.error ||
                        "Could not start video processing."
                    );
                }

                if (!data.job_id) {
                    throw new Error(
                        "The server did not return a job ID."
                    );
                }

                if (pipelineStatus) {
                    pipelineStatus.textContent =
                        data.message || "AI processing started.";
                }

                setButtonState(true, "Processing...");

                await pollProgress(data.job_id);

            } catch (error) {
                showError(error.message);
                setButtonState(false, "Try Again");
            }
        });
    }

    // Restore monitoring after a refresh if the dashboard provides an active job.
    const dashboard = document.querySelector("[data-active-job-id]");

    if (dashboard) {
        const jobId = dashboard.getAttribute("data-active-job-id");

        if (jobId) {
            setButtonState(true, "Processing...");
            pollProgress(jobId);
        }
    }
});
