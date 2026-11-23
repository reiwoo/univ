import pandas as pd
import streamlit as st
from pathlib import Path

CSV_PATH = Path(__file__).parent / "imdb_top_1000.csv"
@st.cache_data
def load_movies():
    df = pd.read_csv(CSV_PATH)
    df = df.rename(
        columns={
            "Series_Title": "Title",
            "Released_Year": "Year",
            "IMDB_Rating": "IMDb",
            "Meta_score": "Metascore",
            "No_of_Votes": "Votes",
        }
    )
    df["Year"] = pd.to_numeric(df["Year"], errors="coerce")
    df = df.dropna(subset=["Year"])
    df["Year"] = df["Year"].astype(int)
    df["Runtime"] = df["Runtime"].str.replace(" min", "").astype(int)
    df["GenreList"] = df["Genre"].str.split(", ")
    return df

movies = load_movies()
all_genres = sorted(movies["GenreList"].explode().unique())

if "ratings" not in st.session_state:
    st.session_state.ratings = {}

def save_rating(idx):
    value = st.session_state[f"rate_{idx}"]
    if value is None:
        st.session_state.ratings.pop(idx, None)
    else:
        st.session_state.ratings[idx] = value


st.title(":blue[MOVIE CHOOSER]")
st.markdown("Pick movies from the **IMDB Top 999** by your taste and rate them from 1 to 10."
    " Every movie shows both the **IMDB rating** and the **Metascore**."
)

name = st.text_input("What is your name?")
if not name.strip():
    st.info("Please enter your name first.")
    st.stop()
st.write(f"Hi, {name}! Lets find something to watch.")
query = st.text_input("Search by title (optional)")

st.markdown("## :red[Your preferences]")
genres = st.multiselect("Favorite genres (leave empty to see all)", all_genres)

col1, col2 = st.columns(2)
min_imdb = col1.slider("Minimum IMDB rating", 7.6, 9.3, 7.6, step=0.1)
min_meta = col2.slider("Minimum Metascore", 0, 100, 0)
years = st.slider("Release years", int(movies["Year"].min()), int(movies["Year"].max()), (int(movies["Year"].min()), int(movies["Year"].max())))
max_runtime = st.slider("Maximum runtime (minutes)", 60, int(movies["Runtime"].max()), 120)

col3, col4 = st.columns(2)
sort_by = col3.radio("Sort by", ["IMDb", "Metascore", "Year", "Votes"], horizontal=True)
limit = col4.select_slider("How many movies to show", options=[5, 10, 20, 50], value=10)
only_rated = col3.checkbox("Show only movies I've rated")
show_overview = col4.toggle("Show descriptions of movies", value=True)


found = movies[(movies["IMDb"] >= min_imdb) & (movies["Year"].between(years[0], years[1])) & (movies["Runtime"] <= max_runtime)]
if genres:
    found = found[found["GenreList"].apply(lambda g: any(x in genres for x in g))]
if min_meta > 0:
    found = found[found["Metascore"] >= min_meta] 
if query:
    found = found[found["Title"].str.contains(query, case=False)]
if only_rated:
    found = found[found.index.isin(st.session_state.ratings.keys())]
found = found.sort_values(sort_by, ascending=False, na_position="last")

st.markdown(f"### :green[Matching movies]: :green[{len(found)}]")
if found.empty:
    st.write("Nothing found. Check the filters.")
if st.button("Surprise me", type="primary"):
    pick = found.sample(1)
    title = pick["Title"].item()
    year = pick["Year"].item()
    imdb = pick["IMDb"].item()
    st.divider()
    st.write(f"\n\n\nTry watching: :green[**{title}**] :green[({year}), IMDb {imdb}]")

st.divider()
top_movies = found.head(limit)
for idx, m in top_movies.iterrows():
    score = m["Metascore"]
    if score == score:
        meta = f"{int(score)}/100"
    else:
        meta = "n/a"
    st.markdown(f"**{m['Title']}** ({m['Year']}) · {m['Genre']} · {m['Runtime']} min")
    st.markdown(f"⭐ IMDb: **{m['IMDb']}**/10 · 🎯 Metascore: **{meta}** · Director: {m['Director']}")

    if show_overview:
        st.write(m["Overview"])
    saved_rating = st.session_state.ratings.get(idx)

    st.pills(
        "Your rating (1-10)",
        options=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
        default=saved_rating,
        key=f"rate_{idx}",
        on_change=save_rating,
        args=(idx,),
    )
    st.divider()

if len(found) > limit:
    st.write(f"...and {len(found) - limit} more.")

if st.session_state.ratings:
    st.markdown("### My ratings")
    rated_ids = list(st.session_state.ratings.keys())
    cols = ["Title", "Year", "IMDb", "Metascore"]
    rated = movies.loc[rated_ids, cols].copy()

    my_scores = []
    for movie_idx in rated.index:
        my_scores.append(st.session_state.ratings[movie_idx])
    rated.insert(1, "My rating", my_scores)
    rated = rated.reset_index(drop=True)
    st.write(rated)

    count = len(rated)
    avg_rating = rated["My rating"].mean()
    st.write(f"Movies rated: {count}. Your average rating: {avg_rating:.2f}")
    csv = rated.to_csv().encode("utf-8")
    st.download_button(
        label="Download my ratings in CSV",
        data=csv,
        file_name="my_movie_ratings.csv",
        mime="text/csv",
    )

st.markdown("### Comments about the app")
with st.form("review_form"):
    review = st.text_area("Whats missing in this app?")
    submitted = st.form_submit_button("Send")
if submitted:
    st.write("Thank you for your comment!")
    st.write(f"Your comment: {review}")