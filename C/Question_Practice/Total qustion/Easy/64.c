#include <stdio.h>

int main()
{
    for(int i = 1; i <= 3; i++)
    {
        for (int j = 1; j<=4-i; j++)
        {
            printf(" %d ",j);
        }
        printf("\n");
    }

    return 0;
}