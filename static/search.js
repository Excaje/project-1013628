const search = document.querySelector("#search");
const exercises = document.querySelectorAll("#exercises li");
const count = document.querySelector("#count");

function filterExercises() {
    const query = search.value.trim().toLowerCase();
    let matches = 0;

    // Linear search checks each exercise once, including partial matches.
    for (const exercise of exercises) {
        const name = exercise.textContent.toLowerCase();
        exercise.hidden = !name.includes(query);
        if (!exercise.hidden) {
            matches++;
        }
    }

    if (matches === 0) {
        count.textContent = "No matches. Try another name.";
    } else {
        count.textContent = matches === 1 ? "1 exercise" : matches + " exercises";
    }
}

search.addEventListener("input", filterExercises);
filterExercises();
