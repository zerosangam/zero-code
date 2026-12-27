#include <stdio.h>
#include <stdint.h>

int main()
{
    char ch = 's';
    int count = 0;
    char str[] = "sangam";
    for (int i = 0; i < strlen(str); i++)
    {
        if (str[i] == ch)
        {
            count++;
        }
    }
    printf("%d\n", count);

    return 0;
}