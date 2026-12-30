const sets = document.querySelector("#sets");
const addSet = document.querySelector("#add-set");

document.querySelectorAll(".set-row button").forEach(button => {
    button.addEventListener("click", removeSet);
});

function removeSet() {
    if (sets.childElementCount > 1) {
        this.closest("fieldset").remove();
        sets.querySelectorAll("legend").forEach((legend, index) => {
            legend.textContent = "Set " + (index + 1);
        });
    }
}

addSet.addEventListener("click", () => {
    const previous = sets.lastElementChild;
    const row = previous.cloneNode(true);
    row.querySelector("legend").textContent = "Set " + (sets.childElementCount + 1);
    row.querySelector("select").value = previous.querySelector("select").value;
    for (const input of row.querySelectorAll("input")) {
        input.value = "";
    }
    row.querySelector("button").addEventListener("click", removeSet);
    sets.append(row);
    row.querySelector("select").focus();
});
