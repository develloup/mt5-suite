cmake_minimum_required(VERSION 3.28)
if(NOT DEFINED DESTINATION OR DESTINATION STREQUAL "")
    message(FATAL_ERROR "Runtime dependency destination is required")
endif()
file(MAKE_DIRECTORY "${DESTINATION}")
set(arguments)
if(EXECUTABLES)
    list(APPEND arguments EXECUTABLES ${EXECUTABLES})
endif()
if(LIBRARIES)
    list(APPEND arguments LIBRARIES ${LIBRARIES})
endif()
if(MODULES)
    list(APPEND arguments MODULES ${MODULES})
endif()
file(GET_RUNTIME_DEPENDENCIES
    ${arguments}
    DIRECTORIES ${SEARCH_DIRS}
    CONFLICTING_DEPENDENCIES_PREFIX conflicts
    RESOLVED_DEPENDENCIES_VAR resolved
    UNRESOLVED_DEPENDENCIES_VAR unresolved
    PRE_EXCLUDE_REGEXES "api-ms-.*" "ext-ms-.*"
        "^libc\\.so.*" "^libm\\.so.*" "^libdl\\.so.*" "^libpthread\\.so.*"
        "^libresolv\\.so.*" "^libutil\\.so.*" "^librt\\.so.*" "^ld-linux.*" "^libstdc[+][+]\\.so.*" "^libgcc_s\\.so.*"
    POST_EXCLUDE_REGEXES ".*[/\\\\][Ww][Ii][Nn][Dd][Oo][Ww][Ss][/\\\\].*")
# A system Qt dependency can resolve a SONAME through ldconfig while Arrow
# resolves the same SONAME from our private stage. Select only the explicitly
# staged candidate, never an arbitrary first path or a suppressed dependency.
foreach(name IN LISTS conflicts_FILENAMES)
    if(NOT PRIVATE_RUNTIME_DIR OR NOT EXISTS "${PRIVATE_RUNTIME_DIR}/${name}")
        message(FATAL_ERROR "Multiple conflicting paths found for ${name}: ${conflicts_${name}}; no staged runtime candidate")
    endif()
    file(REAL_PATH "${PRIVATE_RUNTIME_DIR}" private_root)
    file(REAL_PATH "${PRIVATE_RUNTIME_DIR}/${name}" preferred)
    cmake_path(IS_PREFIX private_root "${preferred}" NORMALIZE inside)
    if(NOT inside)
        message(FATAL_ERROR "Private runtime candidate escapes staging: ${preferred}")
    endif()
    set(matched FALSE)
    foreach(candidate IN LISTS conflicts_${name})
        file(REAL_PATH "${candidate}" actual)
        if(actual STREQUAL preferred)
            set(matched TRUE)
        endif()
    endforeach()
    if(NOT matched)
        message(FATAL_ERROR "Staged ${name} was not among the resolved candidates")
    endif()
    message(STATUS "Runtime SONAME ${name}: selected staged library ${preferred}")
    list(APPEND resolved "${preferred}")
endforeach()
list(REMOVE_DUPLICATES resolved)
if(unresolved)
    message(FATAL_ERROR "Unresolved runtime dependencies: ${unresolved}")
endif()
foreach(library IN LISTS resolved)
    get_filename_component(name "${library}" NAME)
    file(REAL_PATH "${library}" source)
    file(REAL_PATH "${DESTINATION}/${name}" target)
    if(NOT source STREQUAL target)
        file(COPY "${library}" DESTINATION "${DESTINATION}" FOLLOW_SYMLINK_CHAIN)
    endif()
endforeach()
