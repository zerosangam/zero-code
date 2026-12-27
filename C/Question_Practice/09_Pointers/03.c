#include <stdio.h>

int str(char ch[])
{
    int i = 0;
    while (ch[i] != '\0')
    {
        i++;
    }
    return i;
}

int main()
{
    char ch[] = "sangam";

    printf("%d\n", str(ch));

    return 0;
}