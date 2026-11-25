UNILINK PHOTO PATH FIX

This build fixes photo paths so uploads and feed rendering use the project folder,
not the process working directory. The database stores project-relative media paths.
The renderer also tries compatible legacy path locations for older posts.

INSTALL:
1. Back up your existing UniLink project folder.
2. Extract this ZIP.
3. Copy the files from the extracted UniLink folder into your existing UniLink folder.
4. Keep your existing unilink.db file. This ZIP intentionally does not include a database.
5. Keep the media folder beside main.py. Existing image files must remain in that folder
   (or in their original saved location) for old image posts to display.
6. Run main.py from the project folder.

If an old image file was deleted or never copied into the media folder, the code cannot
recreate it. Select the original image again and publish a new image post.
